"""Requêtes SQL sur les tickets. Toutes paramétrées."""

import json
import sqlite3
from typing import Any

# today est un paramètre nommé :today. Une relance est en retard au-delà de 10 jours.
OVERDUE_AFTER_DAYS = 10

BASE_SELECT = """
SELECT t.*, c.name AS client_name, c.email AS client_email,
       (r.ticket_id IS NOT NULL AND r.invalidated_on IS NULL) AS tva_known,
       r.invalidated_on AS rule_invalidated_on, r.rate_pct, r.rule_code, r.mention, r.source,
       m.relance_on, m.info_asked_on,
       CASE WHEN t.step = 'envoye'
            THEN CAST(julianday(:today) - julianday(COALESCE(m.relance_on, t.sent_date, t.date)) AS INTEGER)
       END AS elapsed_days,
       CASE WHEN t.step IN ('a_faire', 'en_cours', 'info_manquante')
            THEN CAST(julianday(:today) - julianday(m.info_asked_on) AS INTEGER)
       END AS info_elapsed_days
FROM tickets t
JOIN clients c ON c.id = t.client_id
LEFT JOIN applied_rules r ON r.ticket_id = t.id
LEFT JOIN (
    SELECT ticket_id,
           MAX(CASE WHEN kind = 'relance' THEN substr(sent_at, 1, 10) END) AS relance_on,
           -- Une réponse saisie après l'envoi veut dire que le client a répondu. L'ordre vient du
           -- numéro de l'historique : deux actions peuvent tomber dans la même seconde.
           MAX(CASE WHEN kind = 'demande_info' AND NOT EXISTS (
                   SELECT 1 FROM ticket_history h
                   WHERE h.ticket_id = emails.ticket_id AND h.kind IN ('chantier', 'montant')
                     AND h.id > (SELECT MAX(s.id) FROM ticket_history s
                                 WHERE s.email_id = emails.id AND s.kind = 'email_envoye'))
               THEN substr(sent_at, 1, 10) END) AS info_asked_on
    FROM emails WHERE status = 'envoye' GROUP BY ticket_id
) m ON m.ticket_id = t.id
"""

ISSUE_SQL = {
    "doublon": "duplicate_possible = 1",
    "date": "date IS NULL",
    "montant": "amount_ht IS NULL",
    "tva": "tva_known = 0",
    "statut": "step = 'a_clarifier'",
}

URGENCY_SQL = f"""
CASE WHEN step = 'envoye' AND elapsed_days > {OVERDUE_AFTER_DAYS} THEN 0
     WHEN step = 'a_valider' THEN 1 WHEN step = 'info_manquante' THEN 2
     WHEN step = 'a_faire' THEN 3 WHEN step = 'en_cours' THEN 4
     WHEN step = 'a_clarifier' THEN 5 WHEN step = 'envoye' THEN 6
     WHEN step = 'accepte' THEN 7 ELSE 8 END
"""

ORDERS = {
    "urgence": f"{URGENCY_SQL}, COALESCE(elapsed_days, 0) DESC, date IS NULL, date, id",
    "date": "date IS NULL, date DESC, id",
}


def _like(text: str) -> str:
    return (
        "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    )


def build_where(filters: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if filters.get("step"):
        names = [f"step{i}" for i in range(len(filters["step"]))]
        clauses.append("step IN (" + ", ".join(f":{n}" for n in names) + ")")
        params.update(zip(names, filters["step"], strict=True))
    if filters.get("client"):
        clauses.append("fold(client_name) LIKE fold(:client) ESCAPE '\\'")
        params["client"] = _like(filters["client"])
    if filters.get("q"):
        clauses.append(
            "fold(reference || ' ' || subject || ' ' || client_name || ' ' || COALESCE(city, '')) "
            "LIKE fold(:q) ESCAPE '\\'"
        )
        params["q"] = _like(filters["q"])
    if filters.get("overdue") is not None:
        op = ">" if filters["overdue"] else "<="
        # Sans date connue, le devis n'est pas compté en retard (ni dans l'un, ni dans l'autre).
        clauses.append(f"elapsed_days {op} {OVERDUE_AFTER_DAYS}")
    if filters.get("issue"):
        clauses.append(ISSUE_SQL[filters["issue"]])
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def select_rows(
    conn: sqlite3.Connection,
    today: str,
    filters: dict[str, Any] | None = None,
    sort: str = "urgence",
    limit: int | None = None,
    offset: int = 0,
) -> list[sqlite3.Row]:
    where, params = build_where(filters or {})
    sql = f"SELECT * FROM ({BASE_SELECT}){where} ORDER BY {ORDERS[sort]}"
    params["today"] = today
    if limit is not None:
        sql += " LIMIT :limit OFFSET :offset"
        params.update(limit=limit, offset=offset)
    return conn.execute(sql, params).fetchall()


def aggregate(
    conn: sqlite3.Connection, today: str, filters: dict[str, Any]
) -> sqlite3.Row:
    where, params = build_where(filters)
    params["today"] = today
    return conn.execute(
        f"SELECT COUNT(*) AS n, SUM(amount_ht) AS total, "
        f"SUM(amount_ht IS NULL) AS unknown_amounts, SUM(duplicate_possible) AS duplicates, "
        f"SUM(step = 'envoye' AND sent_date IS NULL) AS no_sent_date "
        f"FROM ({BASE_SELECT}){where}",
        params,
    ).fetchone()


def get_row(conn: sqlite3.Connection, ticket_id: int, today: str) -> sqlite3.Row | None:
    return conn.execute(
        f"SELECT * FROM ({BASE_SELECT}) WHERE id = :id",
        {"id": ticket_id, "today": today},
    ).fetchone()


def extra_missing(
    conn: sqlite3.Connection, ids: list[int]
) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = {i: [] for i in ids}
    if not ids:
        return out
    marks = ",".join("?" * len(ids))
    for r in conn.execute(
        f"SELECT * FROM ticket_missing WHERE ticket_id IN ({marks}) ORDER BY id", ids
    ):
        out[r["ticket_id"]].append(
            {
                "information": r["information"],
                "reason": r["reason"],
                "question": r["question"],
                "input": r["input"],
                "choices": json.loads(r["choices"]),
            }
        )
    return out


def apply_rule(conn: sqlite3.Connection, ticket_id: int, tva: dict[str, Any], day: str) -> None:
    """Règle de TVA calculée par le serveur ; remplace celle d'avant, même invalidée."""
    conn.execute(
        "INSERT OR REPLACE INTO applied_rules (ticket_id, rule_code, rate_pct, mention, source, applied_on) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (ticket_id, tva["rule_code"], tva["rate_pct"], tva["mention"], tva["source"], day),
    )


def lines(conn: sqlite3.Connection, ticket_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM ticket_lines WHERE ticket_id = ? ORDER BY rank", (ticket_id,)
    ).fetchall()


def history(conn: sqlite3.Connection, ticket_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM ticket_history WHERE ticket_id = ? ORDER BY at DESC, id DESC",
        (ticket_id,),
    ).fetchall()


def add_history(
    conn: sqlite3.Connection,
    ticket_id: int,
    at: str,
    actor: str,
    kind: str,
    text: str,
    email_id: int | None = None,
) -> None:
    conn.execute(
        "INSERT INTO ticket_history (ticket_id, at, actor, kind, text, email_id) VALUES (?, ?, ?, ?, ?, ?)",
        (ticket_id, at, actor, kind, text, email_id),
    )


def jobs_between(conn: sqlite3.Connection, start: str, end: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM jobs WHERE job_date >= ? AND job_date <= ? ORDER BY job_date, team, id",
        (start, end),
    ).fetchall()


def count_jobs(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
