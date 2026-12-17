"""Dépendances partagées par les routes : client LLM et graphe, créés une fois au démarrage."""
from fastapi import Request

from app.api.erreurs import GrapheIndisponible
from app.services import llm
from app.services.graph import Graphe


def get_llm(request: Request) -> llm.LLMClient:
    return request.app.state.llm


def get_graphe(request: Request) -> Graphe:
    """Le graphe, connecté au premier appel si Neo4j n'était pas prêt au démarrage de l'API."""
    if request.app.state.graphe is None:
        try:
            request.app.state.graphe = Graphe.depuis_env()
        except ConnectionError as error:
            raise GrapheIndisponible(str(error)) from None
    return request.app.state.graphe
