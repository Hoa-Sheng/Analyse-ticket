"""Requêtes SQL sur les comptes et leurs sessions. Toutes paramétrées."""

import sqlite3


def insert(conn: sqlite3.Connection, login: str, password_hash: str) -> None:
    conn.execute(
        "INSERT INTO accounts (login, password_hash) VALUES (?, ?)",
        (login, password_hash),
    )


def get_by_login(conn: sqlite3.Connection, login: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM accounts WHERE login = ?", (login,)).fetchone()


def insert_session(
    conn: sqlite3.Connection, token_hash: str, account_id: int, expires_at: str
) -> None:
    conn.execute(
        "INSERT INTO sessions (token_hash, account_id, expires_at) VALUES (?, ?, ?)",
        (token_hash, account_id, expires_at),
    )


def session_login(conn: sqlite3.Connection, token_hash: str, now: str) -> str | None:
    """Login du compte de la session, si elle existe et n'a pas expiré."""
    row = conn.execute(
        "SELECT a.login FROM sessions s JOIN accounts a ON a.id = s.account_id "
        "WHERE s.token_hash = ? AND s.expires_at > ?",
        (token_hash, now),
    ).fetchone()
    return row["login"] if row else None


def delete_session(conn: sqlite3.Connection, token_hash: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def delete_expired_sessions(conn: sqlite3.Connection, now: str) -> None:
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
