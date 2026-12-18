"""Logique des emails : brouillon, validation sur contenu exact, envoi unique."""

import hashlib
import json
import logging
import re
import sqlite3
from typing import Any

from app.clock import now_iso, today
from app.config import get_settings
from app.db import emails as db
from app.db import tickets as tdb
from app.db.connection import transaction
from app.errors import fail
from app.services import mailer, text
from app.services import missing as miss
from app.services.regles import arrondi

log = logging.getLogger("app.emails")

# Une seule adresse, sans nom ni séparateur.
EMAIL_RE = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+"
)
# Types d'email permis selon l'étape du ticket.
KIND_STEPS = {
    "envoi_devis": ("en_cours", "a_valider"),
    "relance": ("envoye",),
    "demande_info": ("a_clarifier", "a_faire", "en_cours", "info_manquante"),
}
# Étapes où un email en attente garde un sens. Ailleurs, il est annulé et ne peut plus partir.
SEND_STEPS = KIND_STEPS | {"envoi_devis": ("a_valider",)}
KIND_LABELS = {
    "envoi_devis": "envoi du devis",
    "relance": "relance",
    "demande_info": "demande d'information",
}
FIELD_LABELS = {"recipient": "destinataire", "subject": "objet", "body": "texte"}
FROZEN = ("envoye", "annule")


def fingerprint(e: sqlite3.Row) -> str:
    """Empreinte du contenu exact : destinataire, objet, corps, montant, TVA."""
    payload = json.dumps(
        [e["recipient"], e["subject"], e["body"], e["amount_ht"], e["tva_pct"]],
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _price_alerts(e: sqlite3.Row) -> list[dict[str, str]]:
    """Le client lit le texte : le prix et le taux écrits doivent être ceux que Bruno confirme."""
    out: list[dict[str, str]] = []
    must_appear = e["kind"] == "envoi_devis"
    for code, label, expected, written, fmt in (
        (
            "montant_different",
            "montant",
            e["amount_ht"],
            text.amounts_in(e["body"]),
            text.fmt_eur,
        ),
        (
            "tva_differente",
            "taux",
            e["tva_pct"],
            text.rates_in(e["body"]),
            text.fmt_pct,
        ),
    ):
        if expected is None:
            continue  # déjà bloqué plus haut pour un devis
        if expected not in written:
            if must_appear or (written and label == "montant"):
                out.append(
                    {
                        "level": "bloquant",
                        "code": code,
                        "text": f"Le texte n'indique pas le bon {label} : il faut {fmt(expected)}.",
                    }
                )
        elif others := sorted({w for w in written if w != expected}):
            out.append(
                {
                    "level": "attention",
                    "code": code,
                    "text": f"Le texte contient aussi un autre {label} : {', '.join(map(fmt, others))}.",
                }
            )
    return out


def _alerts(e: sqlite3.Row) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    rcpt = e["recipient"]
    if not rcpt:
        out.append(
            {
                "level": "bloquant",
                "code": "destinataire_absent",
                "text": "Aucune adresse de destinataire.",
            }
        )
    elif not EMAIL_RE.fullmatch(rcpt):
        out.append(
            {
                "level": "bloquant",
                "code": "destinataire_invalide",
                "text": "L'adresse du destinataire n'est pas valide.",
            }
        )
    if text.PLACEHOLDER in e["body"]:
        out.append(
            {
                "level": "bloquant",
                "code": "texte_a_completer",
                "text": f"Le texte contient encore « {text.PLACEHOLDER} ».",
            }
        )
    if e["kind"] == "envoi_devis":
        if e["amount_ht"] is None:
            out.append(
                {
                    "level": "bloquant",
                    "code": "montant_inconnu",
                    "text": "Le montant HT du devis est inconnu.",
                }
            )
        if e["tva_pct"] is None:
            out.append(
                {
                    "level": "bloquant",
                    "code": "tva_inconnue",
                    "text": "Le taux de TVA est inconnu.",
                }
            )
    if e["kind"] != "demande_info":
        out += _price_alerts(e)
    return out


def view(e: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": e["id"],
        "ticket_id": e["ticket_id"],
        "kind": e["kind"],
        "status": e["status"],
        "recipient": e["recipient"],
        "subject": e["subject"],
        "body": e["body"],
        "amount_ht": miss.known(e["amount_ht"], None, miss.MISSING_AMOUNT),
        "tva_pct": miss.known(e["tva_pct"], None, miss.MISSING_EMAIL_TVA),
        "sources": json.loads(e["sources"]),
        "alerts": _alerts(e),
        "version": e["version"],
        "validated_at": e["validated_at"],
        "sent_at": e["sent_at"],
        "simulated": bool(e["simulated"]),
        "error": e["error"],
    }


def _load(conn: sqlite3.Connection, email_id: int) -> sqlite3.Row:
    e = db.get(conn, email_id)
    if e is None:
        fail(404, "email_inconnu", "Cet email n'existe pas.")
    return e


def _check_editable(e: sqlite3.Row, version: int) -> None:
    if e["status"] in FROZEN:
        fail(
            409,
            "email_fige",
            "Cet email est envoyé ou annulé : il ne peut plus changer.",
        )
    if e["sending"]:
        fail(409, "envoi_en_cours", "Un envoi est en cours pour cet email.")
    if e["version"] != version:
        fail(
            409,
            "version_perimee",
            "Cet email a changé depuis son affichage. Recharge-le avant de continuer.",
        )


def list_emails(
    conn: sqlite3.Connection, status: str | None, ticket_id: int | None
) -> list[dict[str, Any]]:
    return [view(e) for e in db.list_(conn, status, ticket_id)]


def get_email(conn: sqlite3.Connection, email_id: int) -> dict[str, Any]:
    return view(_load(conn, email_id))


def _content(t: sqlite3.Row, kind: str) -> dict[str, Any]:
    """Contenu d'un brouillon, d'après l'état actuel du ticket."""
    known = bool(t["tva_known"])
    tva = t["rate_pct"] if known else None
    subject, body = text.build_email(
        kind,
        reference=t["reference"],
        client=t["client_name"],
        subject=t["subject"],
        city=t["city"],
        amount_ht=t["amount_ht"],
        tva_pct=tva,
        mention=t["mention"] if known else None,
        quote_date=t["date"],
        questions=[q["question"] for q in miss.client_questions(t)],
    )
    return {
        "subject": subject,
        "body": body,
        "amount_ht": t["amount_ht"],
        "tva_pct": tva,
        "sources": json.dumps([t["source"]] if known and t["source"] else []),
    }


def sync_with_ticket(conn: sqlite3.Connection, before: sqlite3.Row, at: str) -> None:
    """Après un changement du ticket : met à jour ou annule ses emails en attente.

    Un brouillon que Bruno n'a pas retouché est réécrit. S'il l'a retouché, son texte est gardé et les
    alertes signalent un prix ou un taux qui ne correspond plus.
    """
    ticket_id = before["id"]
    t = tdb.get_row(conn, ticket_id, today().isoformat())
    assert t is not None
    for e in db.for_ticket(conn, ticket_id):
        if e["status"] in FROZEN or e["sending"]:
            continue
        old, new = _content(before, e["kind"]), _content(t, e["kind"])
        untouched = (e["subject"], e["body"]) == (old["subject"], old["body"])
        answered = (
            e["kind"] == "demande_info" and untouched and not miss.client_questions(t)
        )
        if t["step"] not in SEND_STEPS[e["kind"]] or (
            answered and miss.client_questions(before)
        ):
            db.update(
                conn, e["id"], status="annule", validated_at=None, fingerprint=None
            )
            why = (
                "les réponses sont connues" if answered else "le devis a changé d'étape"
            )
            tdb.add_history(
                conn,
                ticket_id,
                at,
                "serveur",
                "email_annule",
                f"Email annulé : {why}.",
                e["id"],
            )
            continue
        if not untouched:
            del new["subject"], new["body"]
        fields = {k: v for k, v in new.items() if v != e[k]}
        if not fields:
            continue
        if e["status"] == "valide":
            fields |= {"status": "brouillon", "validated_at": None, "fingerprint": None}
            tdb.add_history(
                conn,
                ticket_id,
                at,
                "serveur",
                "validation_annulee",
                "Validation de l'email annulée : le devis a changé.",
                e["id"],
            )
        db.update(conn, e["id"], **fields)


def _check_step(t: sqlite3.Row, kind: str) -> None:
    if t["step"] not in SEND_STEPS[kind]:
        fail(
            409,
            "etape_interdite",
            "Le devis a changé d'étape : cet email ne peut plus partir.",
        )


def create_email(conn: sqlite3.Connection, ticket_id: int, kind: str) -> dict[str, Any]:
    at = now_iso()
    with transaction(conn):
        t = tdb.get_row(conn, ticket_id, today().isoformat())
        if t is None:
            fail(404, "ticket_inconnu", "Ce ticket n'existe pas.")
        if t["step"] not in KIND_STEPS[kind]:
            fail(
                409,
                "etape_interdite",
                "Ce type d'email n'est pas permis à l'étape actuelle du ticket.",
            )
        # Un seul email en attente par type : un double clic ne crée pas deux brouillons.
        for existing in db.for_ticket(conn, ticket_id):
            if existing["kind"] == kind and existing["status"] not in FROZEN:
                return view(existing)
        email_id = db.insert(
            conn,
            ticket_id=ticket_id,
            kind=kind,
            status="brouillon",
            recipient=t["client_email"],
            **_content(t, kind),
        )
        tdb.add_history(
            conn,
            ticket_id,
            at,
            "bruno",
            "email_cree",
            f"Brouillon d'email créé : {KIND_LABELS[kind]}.",
            email_id,
        )
        if kind == "envoi_devis" and t["step"] != "a_valider":
            conn.execute(
                "UPDATE tickets SET step = 'a_valider', version = version + 1 WHERE id = ?",
                (ticket_id,),
            )
            tdb.add_history(
                conn,
                ticket_id,
                at,
                "serveur",
                "etape",
                "Étape : En cours puis À valider.",
                email_id,
            )
        result = view(_load(conn, email_id))
    log.info("email %s créé pour le ticket %s (%s)", email_id, ticket_id, kind)
    return result


def patch_email(
    conn: sqlite3.Connection,
    email_id: int,
    version: int,
    changes: dict[str, str | None],
) -> dict[str, Any]:
    """`changes` ne contient que les champs fournis (recipient, subject, body)."""
    at = now_iso()
    with transaction(conn):
        e = _load(conn, email_id)
        _check_editable(e, version)
        if "recipient" in changes:
            changes["recipient"] = (changes["recipient"] or "").strip() or None
        real = {k: v for k, v in changes.items() if v != e[k]}
        cancelled = False
        if real:
            fields: dict[str, Any] = dict(real)
            if e["status"] in ("valide", "echec"):
                cancelled = e["status"] == "valide"
                fields |= {
                    "status": "brouillon",
                    "validated_at": None,
                    "fingerprint": None,
                    "error": None,
                }
            db.update(conn, email_id, **fields)
            note = "Validation annulée." if cancelled else "Modifié."
            tdb.add_history(
                conn,
                e["ticket_id"],
                at,
                "bruno",
                "email_modifie",
                f"Email modifié ({', '.join(FIELD_LABELS[k] for k in real)}). {note}",
                email_id,
            )
        result = view(_load(conn, email_id))
    return result | {"validation_cancelled": cancelled}


def validate_email(
    conn: sqlite3.Connection, email_id: int, version: int
) -> dict[str, Any]:
    at = now_iso()
    with transaction(conn):
        e = _load(conn, email_id)
        _check_editable(e, version)
        if e["status"] not in ("brouillon", "echec"):
            fail(409, "etat_interdit", "Cet email est déjà validé.")
        t = tdb.get_row(conn, e["ticket_id"], today().isoformat())
        assert t is not None
        _check_step(t, e["kind"])
        blocking = [a["text"] for a in _alerts(e) if a["level"] == "bloquant"]
        if blocking:
            fail(
                409, "alerte_bloquante", "Validation impossible : " + " ".join(blocking)
            )
        db.update(
            conn,
            email_id,
            status="valide",
            validated_at=at,
            fingerprint=fingerprint(e),
            error=None,
        )
        tdb.add_history(
            conn, e["ticket_id"], at, "bruno", "email_valide", "Email validé.", email_id
        )
        return view(_load(conn, email_id))


def cancel_email(
    conn: sqlite3.Connection, email_id: int, version: int
) -> dict[str, Any]:
    at = now_iso()
    with transaction(conn):
        e = _load(conn, email_id)
        _check_editable(e, version)
        db.update(conn, email_id, status="annule", validated_at=None, fingerprint=None)
        tdb.add_history(
            conn, e["ticket_id"], at, "bruno", "email_annule", "Email annulé.", email_id
        )
        return view(_load(conn, email_id))


def _same_amount(a: float | None, b: float | None) -> bool:
    return (a is None and b is None) or (
        a is not None and b is not None and arrondi(a) == arrondi(b)
    )


def send_email(
    conn: sqlite3.Connection,
    email_id: int,
    version: int,
    recipient: str | None,
    amount_ht: float | None,
) -> dict[str, Any]:
    """Envoie une seule fois. Renvoie la vue de l'email avec `already_sent`."""
    at = now_iso()
    with transaction(conn):
        e = _load(conn, email_id)
        if e["status"] == "envoye":
            return view(e) | {"already_sent": True}
        if e["status"] == "annule":
            fail(
                409, "email_fige", "Cet email est annulé : il ne peut plus être envoyé."
            )
        if e["status"] != "valide":
            fail(
                409,
                "email_non_valide",
                "Cet email n'est pas validé. Relis-le et valide-le avant de l'envoyer.",
            )
        if e["sending"]:
            fail(
                409,
                "envoi_en_cours",
                "Un envoi est déjà en cours pour cet email. Rien n'a été renvoyé.",
            )
        if e["version"] != version:
            fail(
                409,
                "version_perimee",
                "Cet email a changé depuis son affichage. Recharge-le avant de l'envoyer.",
            )
        if recipient != e["recipient"] or not _same_amount(amount_ht, e["amount_ht"]):
            fail(
                409,
                "confirmation_differente",
                "Le destinataire ou le montant confirmé ne correspond pas à cet email.",
            )
        t = tdb.get_row(conn, e["ticket_id"], today().isoformat())
        assert t is not None
        _check_step(t, e["kind"])
        current_tva = t["rate_pct"] if t["tva_known"] else None
        if (
            e["fingerprint"] != fingerprint(e)
            or not _same_amount(t["amount_ht"], e["amount_ht"])
            or current_tva != e["tva_pct"]
        ):
            fail(
                409,
                "email_non_valide",
                "Le contenu a changé depuis la validation. Relis-le et valide-le de nouveau.",
            )
        if not db.reserve_send(
            conn, email_id
        ):  # garantie « une seule fois » : UPDATE ... WHERE status = 'valide'
            fail(
                409,
                "envoi_en_cours",
                "Un envoi est déjà en cours pour cet email. Rien n'a été renvoyé.",
            )
    # Un arrêt du serveur ici laisse `sending = 1` : voir recover_interrupted.
    simulated = get_settings().email_mode == "simulation"
    try:
        mailer.deliver(email_id)
    except Exception:
        log.exception("échec d'envoi de l'email %s", email_id)
        with transaction(conn):
            db.update(
                conn,
                email_id,
                status="echec",
                sending=0,
                error="L'envoi a échoué. Rien n'a été renvoyé automatiquement.",
            )
            tdb.add_history(
                conn,
                e["ticket_id"],
                at,
                "serveur",
                "email_echec",
                "L'envoi de l'email a échoué.",
                email_id,
            )
            return view(_load(conn, email_id)) | {"already_sent": False}
    with transaction(conn):
        db.update(
            conn,
            email_id,
            status="envoye",
            sending=0,
            sent_at=now_iso(),
            simulated=int(simulated),
            error=None,
        )
        if e["kind"] == "envoi_devis":
            conn.execute(
                "UPDATE tickets SET step = 'envoye', sent_date = ?, version = version + 1 WHERE id = ? AND step = 'a_valider'",
                (today().isoformat(), e["ticket_id"]),
            )
        label = (
            "Email envoyé en simulation : rien n'est parti."
            if simulated
            else "Email envoyé."
        )
        tdb.add_history(
            conn, e["ticket_id"], now_iso(), "serveur", "email_envoye", label, email_id
        )
        result = view(_load(conn, email_id)) | {"already_sent": False}
    log.info("email %s envoyé (ticket %s)", email_id, e["ticket_id"])
    return result


def recover_interrupted(conn: sqlite3.Connection) -> None:
    """Au démarrage : un envoi coupé en route passe en échec, sans jamais être renvoyé tout seul."""
    # shortcut: suppose un seul processus serveur, à revoir avec plusieurs workers.
    with transaction(conn):
        for e in conn.execute("SELECT * FROM emails WHERE sending = 1").fetchall():
            message = (
                "Envoi interrompu. Vérifie dans ta messagerie s'il est parti "
                "avant de le valider de nouveau."
            )
            db.update(conn, e["id"], status="echec", sending=0, error=message)
            tdb.add_history(
                conn,
                e["ticket_id"],
                now_iso(),
                "serveur",
                "email_echec",
                message,
                e["id"],
            )
