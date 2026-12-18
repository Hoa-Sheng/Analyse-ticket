"""Dépendances partagées par les routes : compte connecté, client LLM et graphe créés au premier appel."""

import logging
import sqlite3
from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.api.erreurs import GrapheIndisponible, erreur
from app.db.connection import get_conn
from app.services import auth, llm
from app.services.graph import Graphe

log = logging.getLogger(__name__)

SESSION_COOKIE = "session"
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def require_account(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)], token: SessionToken = None
) -> str:
    """Login du compte connecté. Sans session valide : 401 non_connecte."""
    login = auth.account_for_token(conn, token) if token else None
    if login is None:
        raise erreur(401, "non_connecte", "Connecte-toi pour continuer.")
    return login


def get_llm(request: Request) -> llm.LLMClient:
    if request.app.state.llm is None:
        try:
            request.app.state.llm = llm.client_from_env()
        except ValueError as error:
            log.warning("LLM : %s", error)
            raise erreur(503, "llm_indisponible", "L'assistant n'est pas configuré sur ce serveur.") from None
    return request.app.state.llm


def get_graphe(request: Request) -> Graphe:
    """Le graphe, connecté au premier appel. Nouvel essai à chaque appel tant que Neo4j ne répond pas."""
    if request.app.state.graphe is None:
        try:
            request.app.state.graphe = Graphe.depuis_env()
        except (ConnectionError, ValueError) as error:
            raise GrapheIndisponible(str(error)) from None
    return request.app.state.graphe


def graphe_si_besoin(request: Request) -> Callable[[], Graphe | None]:
    """Pour une route qui marche sans Neo4j : le graphe, ouvert seulement s'il sert ; None s'il ne répond pas."""

    def ouvrir() -> Graphe | None:
        try:
            return get_graphe(request)
        except GrapheIndisponible:
            return None

    return ouvrir
