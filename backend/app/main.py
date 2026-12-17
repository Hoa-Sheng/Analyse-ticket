"""API du copilote des Ateliers Michel. Contrat : docs/api_contrat.md.

Lancement (depuis la racine du dépôt) :
    python -m uvicorn app.main:app --app-dir backend --reload
Documentation interactive : http://127.0.0.1:8000/docs

Le front appelle les routes préfixées par /api. Les adresses autorisées à l'appeler depuis un
navigateur (CORS) sont dans FRONT_ORIGINS (voir .env.example).
"""
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import erreurs
from app.api.deps import get_graphe
from app.api.routes import assistant, devis
from app.services import llm
from app.services.assistant import Conversations
from app.services.graph import Graphe

log = logging.getLogger(__name__)
ORIGINES_PAR_DEFAUT = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"


@asynccontextmanager
async def cycle_de_vie(app: FastAPI):
    # L'API démarre même si le LLM ou Neo4j ne sont pas prêts : les routes qui en ont besoin répondent 503,
    # les autres (le recalcul du pré-devis n'utilise pas le LLM) fonctionnent.
    try:
        app.state.llm = llm.client_from_env()
    except ValueError as error:   # configuration du LLM incomplète dans .env
        log.warning("LLM non configuré : %s", error)
        app.state.llm = None
    app.state.conversations = Conversations()
    try:
        app.state.graphe = Graphe.depuis_env()
    except ConnectionError as error:   # Neo4j arrêté, mal configuré ou identifiants refusés
        log.warning("%s", error)
        app.state.graphe = None
    yield
    if app.state.graphe:
        app.state.graphe.close()


app = FastAPI(title="Copilote Ateliers Michel", version="0.1.0", lifespan=cycle_de_vie,
              description="Pré-devis et assistant du référentiel. Toutes les données sont fictives.")
erreurs.installer(app)   # avant le CORS : voir erreurs.installer
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in (llm.read_env().get("FRONT_ORIGINS") or ORIGINES_PAR_DEFAUT).split(",") if o.strip()],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
)

api = APIRouter(prefix="/api")
api.include_router(devis.router)
api.include_router(assistant.router)


@api.get("/sante", summary="Vérifie que l'API et le graphe répondent", tags=["santé"])
def sante(graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict:
    graphe.driver.verify_connectivity()   # une panne devient 503 graphe_indisponible (erreurs.installer)
    return {"api": "ok", "graphe": "ok"}


app.include_router(api)
