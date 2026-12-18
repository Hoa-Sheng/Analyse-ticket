"""Dépendances partagées par les routes : client LLM et graphe, créés au premier appel."""
import logging

from fastapi import Request

from app.api.erreurs import GrapheIndisponible, erreur
from app.services import llm
from app.services.graph import Graphe

log = logging.getLogger(__name__)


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
