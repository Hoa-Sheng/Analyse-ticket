"""Connexion SQLite. Une connexion par requête (FastAPI exécute les routes `def` dans plusieurs threads)."""

import sqlite3
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import REPO_ROOT, get_settings

SCHEMA_PATH = REPO_ROOT / "db" / "schema.sql"


def to_db_bool(value: bool | None) -> int | None:
    """Oui/non vers SQLite (1/0) ; inconnu reste NULL."""
    return None if value is None else int(value)


def from_db_bool(value: int | None) -> bool | None:
    return None if value is None else bool(value)


def fold(text: str | None) -> str | None:
    """Texte sans accents ni majuscules, pour que « helene » trouve « Hélène »."""
    if text is None:
        return None
    # « œ » et « æ » ne se décomposent pas : « bœuf » doit trouver « boeuf ».
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("œ", "oe").replace("æ", "ae"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def connect(path: Path | None = None) -> sqlite3.Connection:
    # isolation_level=None : les transactions sont explicites (voir `transaction`).
    conn = sqlite3.connect(
        path or get_settings().database_path,
        timeout=10,
        isolation_level=None,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.create_function("fold", 1, fold, deterministic=True)
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: Path | None = None) -> None:
    conn = connect(path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    finally:
        conn.close()


def get_conn() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Transaction qui prend le verrou d'écriture tout de suite : lecture puis écriture sans course."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
