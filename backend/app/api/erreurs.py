"""Erreurs au format de docs/api_contrat.md §1 : {"detail": {"code", "message", ...}}.

Le message est affichable tel quel par le front.
"""
import logging
import math

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from app.services import llm

log = logging.getLogger(__name__)


class GrapheIndisponible(Exception):
    pass


def erreur(status: int, code: str, message: str, headers: dict | None = None, **extra) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message, **extra}, headers=headers)


def erreur_llm(error: llm.AllProvidersFailed) -> HTTPException:
    """429 si un fournisseur a dit quand réessayer (quota par minute), 503 sinon."""
    log.warning("LLM : %s", error)
    delais = [e.retry_after for e in error.errors if e.retry_after is not None]
    if delais:
        secondes = math.ceil(min(delais))
        return erreur(429, "quota_atteint", f"Le quota du LLM est atteint. Réessaie dans {secondes} s.",
                      headers={"Retry-After": str(secondes)}, retry_after_s=secondes)
    return erreur(503, "llm_indisponible", "Aucun LLM ne répond pour le moment. Réessaie dans quelques minutes.")


def installer(app: FastAPI) -> None:
    """Traduit les pannes du LLM et de Neo4j en erreurs du contrat, quelle que soit la route.

    Pas de CORS : le front est servi par l'API, à la même adresse (main.py). Si le front part un
    jour sur une autre adresse, ajouter le CORS APRÈS cet appel : sinon les réponses 500 du filet
    partent sans en-tête CORS et le navigateur les masque derrière une « erreur CORS ».
    """
    from neo4j.exceptions import ServiceUnavailable, SessionExpired

    @app.middleware("http")
    async def _filet(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception:   # tout ce qui n'a pas de gestionnaire : bug ou panne imprévue
            log.exception("Erreur interne sur %s %s", request.method, request.url.path)
            return JSONResponse({"detail": {"code": "erreur_interne",
                                            "message": "Erreur interne du serveur. Réessaie ; si elle se répète, "
                                                       "signale-la avec l'heure de l'erreur."}}, 500)

    def reponse(exc: HTTPException) -> JSONResponse:
        return JSONResponse({"detail": exc.detail}, exc.status_code, headers=exc.headers)

    @app.exception_handler(llm.AllProvidersFailed)
    async def _llm(request: Request, exc: llm.AllProvidersFailed):
        return reponse(erreur_llm(exc))

    async def _graphe(request: Request, exc: Exception):
        log.warning("Neo4j : %s", exc)
        # GrapheIndisponible porte la cause exacte (arrêté, identifiants refusés, .env incomplet), sans secret.
        message = str(exc) if isinstance(exc, GrapheIndisponible) else \
            "Le graphe de connaissances ne répond pas. Vérifie que Neo4j est démarré."
        return reponse(erreur(503, "graphe_indisponible", message))

    for exc_type in (GrapheIndisponible, ServiceUnavailable, SessionExpired):
        app.add_exception_handler(exc_type, _graphe)
