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
    app.state.llm = llm.client_from_env()
    app.state.conversations = Conversations()
    try:
        app.state.graphe = Graphe.depuis_env()
    except ConnectionError as error:   # l'API démarre quand même et répond 503 tant que Neo4j est absent
        log.warning("%s", error)
        app.state.graphe = None
    yield
    if app.state.graphe:
        app.state.graphe.close()


app = FastAPI(title="Copilote Ateliers Michel", version="0.1.0", lifespan=cycle_de_vie,
              description="Pré-devis et assistant du référentiel. Toutes les données sont fictives.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in (llm.read_env().get("FRONT_ORIGINS") or ORIGINES_PAR_DEFAUT).split(",") if o.strip()],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
)
erreurs.installer(app)

api = APIRouter(prefix="/api")
api.include_router(devis.router)
api.include_router(assistant.router)


@api.get("/sante", summary="Vérifie que l'API et le graphe répondent", tags=["santé"])
def sante(graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict:
    graphe.driver.verify_connectivity()   # une panne devient 503 graphe_indisponible (erreurs.installer)
    return {"api": "ok", "graphe": "ok"}


app.include_router(api)
