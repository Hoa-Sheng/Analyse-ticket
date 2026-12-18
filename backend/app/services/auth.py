"""Comptes et sessions : mot de passe haché par scrypt, jeton de session dont seule l'empreinte est gardée.

Les sessions se mesurent en temps réel UTC, pas avec app/clock.py (date fixe en démonstration).
"""

import hashlib
import hmac
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta

from app.db import accounts as db

SESSION_DURATION = timedelta(days=7)
SCRYPT_PARAMS = {"n": 2**14, "r": 8, "p": 1}
# Haché comme un vrai compte : sans compte, la réponse prend le même temps et ne dit pas
# si l'identifiant existe. Son empreinte vide ne correspond à aucun mot de passe.
UNKNOWN_ACCOUNT_HASH = f"scrypt${'00' * 16}$"


def _scrypt(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, **SCRYPT_PARAMS).hex()


def _password_matches(password: str, stored: str) -> bool:
    _, salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), digest)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def create_account(conn: sqlite3.Connection, login: str, password: str) -> None:
    if not login.strip() or not password:
        raise ValueError("L'identifiant et le mot de passe ne peuvent pas être vides.")
    salt = secrets.token_bytes(16)
    try:
        db.insert(conn, login, f"scrypt${salt.hex()}${_scrypt(password, salt)}")
    except sqlite3.IntegrityError:
        raise ValueError(f"Le compte « {login} » existe déjà.") from None


def open_session(conn: sqlite3.Connection, login: str, password: str) -> str | None:
    """Jeton de la nouvelle session, ou None si l'identifiant ou le mot de passe est faux."""
    account = db.get_by_login(conn, login)
    stored = account["password_hash"] if account else UNKNOWN_ACCOUNT_HASH
    if not _password_matches(password, stored) or account is None:
        return None
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    db.delete_expired_sessions(conn, _iso(now))
    db.insert_session(
        conn, _token_hash(token), account["id"], _iso(now + SESSION_DURATION)
    )
    return token


def account_for_token(conn: sqlite3.Connection, token: str) -> str | None:
    """Login du compte connecté avec ce jeton, ou None si la session est inconnue ou expirée."""
    return db.session_login(conn, _token_hash(token), _iso(datetime.now(UTC)))


def close_session(conn: sqlite3.Connection, token: str) -> None:
    db.delete_session(conn, _token_hash(token))
