"""Connexion par compte : la session tient dans un cookie HttpOnly."""

import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import SESSION_COOKIE, SessionToken, require_account
from app.api.erreurs import erreur
from app.db.connection import get_conn
from app.schemas.auth import Account, Credentials
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])
Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


def _cookie_options(request: Request) -> dict[str, Any]:
    """Options communes à la pose et à l'effacement du cookie. Secure dès que le site est en HTTPS."""
    return {
        "path": "/",
        "httponly": True,
        "samesite": "lax",
        "secure": request.url.scheme == "https",
    }


@router.post("/login", response_model=Account)
def login(
    body: Credentials, request: Request, response: Response, conn: Conn
) -> dict[str, str]:
    token = auth.open_session(conn, body.login, body.password)
    if token is None:
        raise erreur(
            401, "identifiants_invalides", "Identifiant ou mot de passe incorrect."
        )
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(auth.SESSION_DURATION.total_seconds()),
        **_cookie_options(request),
    )
    return {"login": body.login}


@router.post("/logout")
def logout(
    request: Request, response: Response, conn: Conn, token: SessionToken = None
) -> dict[str, Any]:
    if token:
        auth.close_session(conn, token)
    response.delete_cookie(SESSION_COOKIE, **_cookie_options(request))
    return {}


@router.get("/me", response_model=Account)
def me(login: Annotated[str, Depends(require_account)]) -> dict[str, str]:
    return {"login": login}
