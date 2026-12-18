"""Tableau de bord : tout vient des mêmes requêtes que la liste des tickets, donc les chiffres concordent."""

import sqlite3
from datetime import date, timedelta
from typing import Any

from app.clock import today
from app.db import tickets as db
from app.services import missing as miss
from app.services import text
from app.services import tickets as tsvc

HORIZON_DAYS = 14
OPEN_STEPS = ["a_faire", "en_cours", "info_manquante", "a_valider"]
DECIDED_STEPS = ["accepte", "refuse"]
MISSING_RATE = {
    "information": "taux_signature",
    "reason": "Aucun devis n'est encore signé ou refusé : il n'y a pas encore de taux.",
    "question": "Un client a-t-il signé ou refusé un de tes devis envoyés ?",
    "input": "texte",
    "choices": [],
}
# Les emails en attente. Ceux d'un devis terminé sont annulés dès le changement d'étape.
PENDING_EMAILS_SQL = "SELECT id, ticket_id, status FROM emails WHERE status IN ('brouillon', 'valide', 'echec') ORDER BY id"
ISSUE_LABELS = {
    "doublon": "Doublon possible",
    "date": "Date du devis inconnue ou incomplète",
    "montant": "Montant illisible ou absent",
    "tva": "Taux de TVA inconnu",
    "statut": "Statut à clarifier",
}


def _title(r: sqlite3.Row) -> str:
    return f"{r['client_name']} : {text.short(r['subject'])}"


def _waiting_text(r: sqlite3.Row, days: int) -> str:
    if r["duplicate_possible"]:
        return f"Sans réponse depuis {days} jours. Doublon possible : vérifie avant de relancer."
    if r["relance_on"]:
        return f"Relancé il y a {days} jours, toujours sans réponse."
    if r["sent_date"]:
        return f"Envoyé il y a {days} jours, sans réponse."
    return f"Devis daté d'il y a {days} jours, sans réponse. Date d'envoi inconnue."


def _todo(conn: sqlite3.Connection, day: str) -> list[dict[str, Any]]:
    items: list[tuple[int, int, dict[str, Any]]] = []  # (urgence, -jours, élément)
    by_id = {r["id"]: r for r in db.select_rows(conn, day)}
    extras = db.extra_missing(conn, list(by_id))
    pending: set[int] = set()  # l'email en attente est déjà l'action à faire
    for e in conn.execute(PENDING_EMAILS_SQL):
        r = by_id[e["ticket_id"]]
        pending.add(r["id"])
        detail, label = {
            "brouillon": ("Email à relire et à valider.", "Relire et valider"),
            "valide": ("Email validé, prêt à envoyer.", "Envoyer l'email"),
            "echec": ("L'envoi de l'email a échoué.", "Relire et valider"),
        }[e["status"]]
        items.append(
            (
                0,
                0,
                {
                    "kind": "email_a_valider",
                    "ticket_id": r["id"],
                    "email_id": e["id"],
                    "title": _title(r),
                    "detail": detail,
                    "since_days": None,
                    "action_label": label,
                },
            )
        )
    for r in by_id.values():
        if r["id"] in pending or tsvc.waits_for_client(r):
            continue
        late = (
            r["elapsed_days"] is not None and r["elapsed_days"] > db.OVERDUE_AFTER_DAYS
        )
        if r["step"] == "envoye" and late:
            days = int(r["elapsed_days"])
            kind, rank, detail, label = (
                "relance_en_retard",
                1,
                _waiting_text(r, days),
                "Préparer la relance",
            )
        elif r["step"] == "info_manquante":
            action = tsvc.next_action(r, extras[r["id"]])
            kind, rank, detail, label, days = (
                "info_manquante",
                2,
                "Tu as les réponses du client."
                if action["kind"] == "reprendre"
                else "Une information manque pour avancer.",
                action["label"],
                None,
            )
        elif r["step"] == "a_valider":  # son email a été annulé
            kind, rank, detail, label, days = (
                "email_a_valider",
                0,
                "Aucun email n'est prêt pour ce devis.",
                "Préparer l'email du devis",
                None,
            )
        elif r["step"] == "a_faire":
            kind, rank, detail, label, days = (
                "devis_a_faire",
                3,
                "Devis à préparer.",
                "Préparer le devis",
                None,
            )
        else:
            continue
        items.append(
            (
                rank,
                -(days or 0),
                {
                    "kind": kind,
                    "ticket_id": r["id"],
                    "email_id": None,
                    "title": _title(r),
                    "detail": detail,
                    "since_days": days,
                    "action_label": label,
                },
            )
        )
    items.sort(key=lambda i: (i[0], i[1], i[2]["ticket_id"]))
    return [i[2] for i in items]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n > 1 else ''}"


def _count_notes(
    unknown_amounts: int, duplicates: int, unknown_dates: int = 0
) -> list[str]:
    """Devis laissés hors d'une somme, et doublons comptés dedans : la somme le dit."""
    notes = []
    if unknown_amounts:
        notes.append(
            f"Devis non comptés, car leur montant est inconnu : {unknown_amounts}."
        )
    if unknown_dates:
        notes.append(
            f"Devis non comptés, car leur date est inconnue : {unknown_dates}."
        )
    if duplicates:
        notes.append(f"Doublons possibles comptés avec les autres : {duplicates}.")
    return notes


def _open_figure(counts: dict[str, int]) -> dict[str, Any]:
    return {
        "key": "devis_en_cours",
        "label": "Devis en cours",
        "value": miss.known(float(sum(counts[s] for s in OPEN_STEPS)), None, None),
        "unit": "devis",
        "note": ", ".join(tsvc.STEP_LABELS[s] for s in OPEN_STEPS) + ".",
        "filter": {"step": OPEN_STEPS},
    }


def _signing_figure(counts: dict[str, int]) -> dict[str, Any]:
    signed, decided = counts["accepte"], counts["accepte"] + counts["refuse"]
    return {
        "key": "taux_signature",
        "label": "Taux de signature",
        "value": miss.known(
            float(round(100 * signed / decided)) if decided else None,
            None,
            MISSING_RATE,
        ),
        "unit": "pct",
        "note": f"{_plural(signed, 'signé')} sur {_plural(decided, 'décidé')}."
        if decided
        else None,
        "filter": {"step": DECIDED_STEPS},
    }


def _amount_figure(conn: sqlite3.Connection, day: str) -> dict[str, Any]:
    flt = {"step": ["envoye"]}
    agg = db.aggregate(conn, day, flt)
    notes = _count_notes(agg["unknown_amounts"], agg["duplicates"])
    if agg["no_sent_date"]:
        notes.append(
            f"Date d'envoi inconnue pour {agg['no_sent_date']} devis : la date du devis est utilisée."
        )
    unknown = agg["n"] > 0 and agg["unknown_amounts"] == agg["n"]
    missing = {
        **miss.MISSING_AMOUNT,
        "reason": "Aucun montant connu parmi les devis envoyés.",
    }
    return {
        "key": "montant_en_attente",
        "label": "Montant en attente de réponse",
        "value": miss.known(
            None if unknown else float(agg["total"] or 0), None, missing
        ),
        "unit": "eur",
        "note": " ".join(notes) or None,
        "filter": flt,
    }


def _revenue_by_month(conn: sqlite3.Connection, day: str) -> dict[str, Any]:
    """Montants HT signés et en attente de réponse, rangés par mois de la date du devis."""
    totals: dict[str, dict[str, float]] = {}
    unknown_amounts = unknown_dates = duplicates = 0
    for r in db.select_rows(conn, day, {"step": ["accepte", "envoye"]}):
        if r["amount_ht"] is None:
            unknown_amounts += 1
        elif r["date"] is None:
            unknown_dates += 1
        else:
            month = totals.setdefault(r["date"][:7], {"signed": 0.0, "awaiting": 0.0})
            month["signed" if r["step"] == "accepte" else "awaiting"] += r["amount_ht"]
            duplicates += r["duplicate_possible"]
    # Un mois sans devis entre le premier et le dernier reste affiché, à zéro.
    # Rang du mois : compté en mois depuis l'an 0, pour parcourir les mois d'affilée.
    rank = [int(m[:4]) * 12 + int(m[5:7]) - 1 for m in totals]
    months = [
        f"{i // 12}-{i % 12 + 1:02d}"
        for i in range(min(rank, default=0), max(rank, default=-1) + 1)
    ]
    return {
        "items": [
            {"month": m, **totals.get(m, {"signed": 0.0, "awaiting": 0.0})}
            for m in months
        ],
        "note": " ".join(_count_notes(unknown_amounts, duplicates, unknown_dates))
        or None,
    }


def _jobs(conn: sqlite3.Connection, start: date) -> dict[str, Any]:
    rows = db.jobs_between(
        conn, start.isoformat(), (start + timedelta(days=HORIZON_DAYS - 1)).isoformat()
    )
    items = [
        {
            "week": date.fromisoformat(r["job_date"]).isocalendar().week,
            "day": r["job_date"],
            "team": r["team"],
            "client": r["client"],
            "place": r["place"],
            "work": r["work"],
            "planned_hours": r["planned_hours"],
        }
        for r in rows
    ]
    reason = None
    if not items:
        reason = (
            f"Aucune pose prévue dans les {HORIZON_DAYS} prochains jours."
            if db.count_jobs(conn)
            else "Aucun planning de pose n'est enregistré."
        )
    return {"items": items, "empty_reason": reason}


def get_dashboard(conn: sqlite3.Connection) -> dict[str, Any]:
    start = today()
    day = start.isoformat()
    counts = {s: db.aggregate(conn, day, {"step": [s]})["n"] for s in tsvc.STEP_LABELS}
    return {
        "todo": _todo(conn, day),
        "figures": [
            _open_figure(counts),
            _signing_figure(counts),
            _amount_figure(conn, day),
        ],
        "steps": [
            {"step": s, "count": n, "filter": {"step": [s]}} for s, n in counts.items()
        ],
        "revenue_by_month": _revenue_by_month(conn, day),
        "upcoming_jobs": _jobs(conn, start),
        "data_issues": [
            {
                "kind": k,
                "label": ISSUE_LABELS[k],
                "count": db.aggregate(conn, day, {"issue": k})["n"],
                "filter": {"issue": k},
            }
            for k in db.ISSUE_SQL
        ],
    }
