"""Requêtes SQL sur les emails. Toutes paramétrées."""

import sqlite3


def get(conn: sqlite3.Connection, email_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM emails WHERE id = ?", (email_id,)).fetchone()


def list_(
    conn: sqlite3.Connection, status: str | None, ticket_id: int | None
) -> list[sqlite3.Row]:
    sql, params = "SELECT * FROM emails WHERE 1 = 1", []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if ticket_id is not None:
        sql += " AND ticket_id = ?"
        params.append(ticket_id)
    return conn.execute(sql + " ORDER BY id", params).fetchall()


def for_ticket(conn: sqlite3.Connection, ticket_id: int) -> list[sqlite3.Row]:
    return list_(conn, None, ticket_id)


def insert(conn: sqlite3.Connection, **v: object) -> int:
    cols = ", ".join(v)
    marks = ", ".join(f":{k}" for k in v)
    return int(
        conn.execute(f"INSERT INTO emails ({cols}) VALUES ({marks})", v).lastrowid or 0
    )


def update(conn: sqlite3.Connection, email_id: int, **v: object) -> None:
    sets = ", ".join(f"{k} = :{k}" for k in v)
    conn.execute(
        f"UPDATE emails SET {sets}, version = version + 1 WHERE id = :id",
        {**v, "id": email_id},
    )


def reserve_send(conn: sqlite3.Connection, email_id: int) -> bool:
    """Réserve l'envoi en une seule opération. Faux si l'email n'est plus `valide` ou si un envoi est déjà en cours."""
    cur = conn.execute(
        "UPDATE emails SET sending = 1 WHERE id = ? AND status = 'valide' AND sending = 0",
        (email_id,),
    )
    return cur.rowcount == 1
