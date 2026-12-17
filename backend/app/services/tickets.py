"""Logique des tickets : lecture, filtres, modification. Aucun calcul de TVA ici (il vient de regles.py de Noah)."""

import json
import sqlite3
from typing import Any

from app.clock import now_iso, today
from app.db import emails as emails_db
from app.db import tickets as db
from app.db.connection import transaction
from app.errors import fail
from app.schemas.tickets import TicketPatch
from app.services import missing as miss

# Étapes permises par PATCH. `envoye` n'est jamais permis depuis a_valider : seul l'envoi d'un email y mène.
ALLOWED: dict[str, list[str]] = {
    "a_clarifier": [
        "a_faire",
        "en_cours",
        "info_manquante",
        "a_valider",
        "envoye",
        "accepte",
        "refuse",
    ],
    "a_faire": ["en_cours", "info_manquante", "refuse"],
    "en_cours": ["info_manquante", "a_valider", "refuse"],
    "info_manquante": ["en_cours", "refuse"],
    "a_valider": ["en_cours", "refuse"],
    "envoye": ["en_cours", "accepte", "refuse"],
    "accepte": ["en_cours"],
    "refuse": ["en_cours"],
}
CHANTIER = tuple(miss.CHANTIER_FIELDS)
BOOL_FIELDS = CHANTIER[1:]
STEP_LABELS = {
    "a_clarifier": "À clarifier",
    "a_faire": "À faire",
    "en_cours": "En cours",
    "info_manquante": "Info manquante",
    "a_valider": "À valider",
    "envoye": "Envoyé",
    "accepte": "Accepté",
    "refuse": "Refusé",
}


def _overdue_days(row: sqlite3.Row) -> int | None:
    """Jours sans réponse, seulement si le délai de relance est dépassé."""
    elapsed = row["elapsed_days"]
    if elapsed is not None and elapsed > db.OVERDUE_AFTER_DAYS:
        return int(elapsed)
    return None


def _issues(row: sqlite3.Row) -> list[str]:
    flags = {
        "doublon": bool(row["duplicate_possible"]),
        "date": row["date"] is None,
        "montant": row["amount_ht"] is None,
        "tva": not row["tva_known"],
        "statut": row["step"] == "a_clarifier",
    }
    return [k for k, v in flags.items() if v]


def waits_for_client(row: sqlite3.Row) -> bool:
    """L'information a été demandée au client il y a 10 jours ou moins."""
    asked = row["info_elapsed_days"]
    return asked is not None and asked <= db.OVERDUE_AFTER_DAYS


def _next_action(row: sqlite3.Row) -> dict[str, str]:
    step = row["step"]
    if waits_for_client(row):
        return {"kind": "attendre", "label": "Attendre la réponse du client"}
    if step == "envoye":
        if _overdue_days(row) is not None:
            return {"kind": "relancer", "label": "Relancer le client"}
        return {"kind": "attendre", "label": "Attendre la réponse du client"}
    if step == "en_cours" and (not row["tva_known"] or row["amount_ht"] is None):
        # Un email de devis serait bloqué : il faut d'abord répondre aux questions.
        return {"kind": "completer", "label": "Répondre aux questions en attente"}
    table = {
        "a_clarifier": ("clarifier", "Préciser l'état du devis"),
        "a_faire": ("preparer_devis", "Préparer le devis"),
        "en_cours": ("terminer_devis", "Terminer le devis"),
        "info_manquante": ("demander_info", "Demander l'information manquante"),
        "a_valider": ("valider_email", "Relire et valider l'email"),
        "accepte": ("aucune", "Aucune action"),
        "refuse": ("aucune", "Aucune action"),
    }
    kind, label = table[step]
    return {"kind": kind, "label": label}


def _chantier_raw(row: sqlite3.Row) -> dict[str, str]:
    return json.loads(row["chantier_raw"] or "{}")


def _missing_info(
    row: sqlite3.Row, extras: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not row["tva_known"]:
        out += [miss.missing_chantier(f) for f in miss.TVA_FIELDS if row[f] is None]
        out += extras
    if row["amount_ht"] is None:
        out.append(miss.MISSING_AMOUNT)
    return out


def tva_known_value(row: sqlite3.Row, extras: list[dict[str, Any]]) -> dict[str, Any]:
    if row["tva_known"]:
        return miss.known(row["rate_pct"], row["tva_raw"], None)
    if row["rule_invalidated_on"]:
        reason = miss.MISSING_RECALC
    else:
        needed = _missing_info(row, extras)
        reason = (
            needed[0]
            if needed and needed[0] is not miss.MISSING_AMOUNT
            else miss.MISSING_RULE
        )
    return miss.known(None, row["tva_raw"], reason)


def _resume(row: sqlite3.Row, extras: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "reference": row["reference"],
        "client": {"id": row["client_id"], "name": row["client_name"]},
        "city": row["city"],
        "subject": row["subject"],
        "step": row["step"],
        "source_status": row["source_status"],
        "date": miss.known(row["date"], row["date_raw"], miss.MISSING_DATE),
        "amount_ht": miss.known(
            row["amount_ht"], row["amount_raw"], miss.MISSING_AMOUNT
        ),
        "tva_pct": tva_known_value(row, extras),
        "overdue_days": _overdue_days(row),
        "issues": _issues(row),
        "next_action": _next_action(row),
        "version": row["version"],
    }


def list_tickets(
    conn: sqlite3.Connection,
    filters: dict[str, Any],
    sort: str,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    day = today().isoformat()
    total = db.aggregate(conn, day, filters)["n"]
    rows = db.select_rows(conn, day, filters, sort, page_size, (page - 1) * page_size)
    extras = db.extra_missing(conn, [r["id"] for r in rows])
    return {
        "items": [_resume(r, extras[r["id"]]) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _load(conn: sqlite3.Connection, ticket_id: int) -> sqlite3.Row:
    row = db.get_row(conn, ticket_id, today().isoformat())
    if row is None:
        fail(404, "ticket_inconnu", "Ce ticket n'existe pas.")
    return row


def _bool(value: int | None) -> bool | None:
    return None if value is None else bool(value)


def get_ticket(conn: sqlite3.Connection, ticket_id: int) -> dict[str, Any]:
    row = _load(conn, ticket_id)
    extras = db.extra_missing(conn, [ticket_id])[ticket_id]
    raws = _chantier_raw(row)
    chantier = {}
    for f in CHANTIER:
        value = row[f] if f == "age_logement_ans" else _bool(row[f])
        chantier[f] = miss.known(value, raws.get(f), miss.missing_chantier(f))
    return {
        **_resume(row, extras),
        "chantier": chantier,
        "lines": [
            {
                k: r[k]
                for k in (
                    "rank",
                    "label",
                    "quantity",
                    "amount_ht",
                    "product_ref",
                    "mapping_status",
                )
            }
            for r in db.lines(conn, ticket_id)
        ],
        "tva": {
            "rate_pct": tva_known_value(row, extras),
            "rule_code": row["rule_code"] if row["tva_known"] else None,
            "mention": row["mention"] if row["tva_known"] else None,
            "sources": [row["source"]] if row["tva_known"] and row["source"] else [],
            "origin": "calcul" if row["tva_known"] else "fichier",
        },
        "missing_info": _missing_info(row, extras),
        "history": [
            {k: h[k] for k in ("at", "actor", "kind", "text", "email_id")}
            for h in db.history(conn, ticket_id)
        ],
        "emails": [
            {
                k: e[k]
                for k in (
                    "id",
                    "ticket_id",
                    "kind",
                    "status",
                    "recipient",
                    "subject",
                    "version",
                    "sent_at",
                    "simulated",
                )
            }
            for e in emails_db.for_ticket(conn, ticket_id)
        ],
        "allowed_steps": ALLOWED[row["step"]],
    }


def sync_emails(conn: sqlite3.Connection, ticket_id: int, at: str, reason: str) -> None:
    """Montant ou TVA du ticket modifiés : les emails non figés reprennent les valeurs du ticket et les validations tombent."""
    row = db.get_row(conn, ticket_id, today().isoformat())
    assert row is not None
    tva = row["rate_pct"] if row["tva_known"] else None
    for e in emails_db.for_ticket(conn, ticket_id):
        if e["status"] in ("envoye", "annule") or e["sending"]:
            continue
        fields: dict[str, Any] = {"amount_ht": row["amount_ht"], "tva_pct": tva}
        if e["status"] == "valide":
            fields |= {"status": "brouillon", "validated_at": None, "fingerprint": None}
            db.add_history(
                conn,
                ticket_id,
                at,
                "serveur",
                "validation_annulee",
                f"Validation de l'email annulée : {reason}",
                e["id"],
            )
        emails_db.update(conn, e["id"], **fields)


def patch_ticket(
    conn: sqlite3.Connection, ticket_id: int, body: TicketPatch
) -> dict[str, Any]:
    at = now_iso()
    with transaction(conn):
        row = _load(conn, ticket_id)
        if row["version"] != body.version:
            fail(
                409,
                "version_perimee",
                "Ce ticket a changé depuis son affichage. Recharge-le avant de modifier.",
            )
        sets: dict[str, Any] = {}
        notes: list[tuple[str, str]] = []  # (kind, text)
        if body.step is not None and body.step != row["step"]:
            if body.step not in ALLOWED[row["step"]]:
                fail(
                    409,
                    "etape_interdite",
                    f"Le passage de « {STEP_LABELS[row['step']]} » à « {STEP_LABELS[body.step]} » n'est pas permis.",
                )
            sets["step"] = body.step
            text = f"Étape : {STEP_LABELS[row['step']]} puis {STEP_LABELS[body.step]}."
            if row["step"] == "a_clarifier" and body.step == "envoye":
                text += " Bruno indique qu'un devis était déjà parti. Aucun email n'a été envoyé."
            notes.append(("etape", text))
        raws = _chantier_raw(row)
        chantier_changed = False
        if body.chantier is not None:
            for f in body.chantier.model_fields_set:
                new = getattr(body.chantier, f)
                new_db = new if f == "age_logement_ans" or new is None else int(new)
                if new_db != row[f]:
                    sets[f] = new_db
                    chantier_changed = True
                    shown = (
                        "inconnu"
                        if new is None
                        else (
                            "oui"
                            if new is True
                            else "non"
                            if new is False
                            else str(new)
                        )
                    )
                    raws[f] = shown
                    notes.append(("chantier", f"{miss.CHANTIER_LABELS[f]} : {shown}."))
            sets["chantier_raw"] = json.dumps(raws)
        amount_changed = (
            "amount_ht" in body.model_fields_set and body.amount_ht != row["amount_ht"]
        )
        if amount_changed:
            sets["amount_ht"] = body.amount_ht
            notes.append(("montant", "Montant HT du devis modifié."))
        if body.note:
            notes.append(("note", body.note))
        if not notes:
            return get_ticket(conn, ticket_id)
        tva_changed = chantier_changed and bool(row["tva_known"])
        if tva_changed:
            conn.execute(
                "UPDATE applied_rules SET invalidated_on = ? WHERE ticket_id = ?",
                (at[:10], ticket_id),
            )
            notes.append(
                (
                    "tva",
                    "Taux de TVA à recalculer : les informations du chantier ont changé.",
                )
            )
        if sets:
            cols = ", ".join(f"{k} = :{k}" for k in sets)
            conn.execute(
                f"UPDATE tickets SET {cols}, version = version + 1 WHERE id = :id",
                {**sets, "id": ticket_id},
            )
        else:
            conn.execute(
                "UPDATE tickets SET version = version + 1 WHERE id = ?", (ticket_id,)
            )
        for kind, text in notes:
            db.add_history(
                conn, ticket_id, at, "bruno" if kind != "tva" else "serveur", kind, text
            )
        if amount_changed or tva_changed:
            sync_emails(conn, ticket_id, at, "le montant ou la TVA du ticket a changé.")
    return get_ticket(conn, ticket_id)
