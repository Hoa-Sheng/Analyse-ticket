import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import erreurs
from app.api.deps import require_account
from app.api.routes import (
    assistant,
    auth,
    dashboard,
    devis,
    emails,
    imports,
    meta,
    tickets,
)
from app.config import REPO_ROOT, check_startup, get_settings
from app.db.connection import connect, init_db
from app.services.assistant import Conversations
from app.services.emails import recover_interrupted

log = logging.getLogger("app")

# Front compilé par `npm run build` : servi par l'API s'il existe (un seul site en ligne).
DIST = REPO_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    init_db()
    conn = connect()
    try:
        recover_interrupted(conn)
    finally:
        conn.close()
    # Le LLM et Neo4j sont ouverts à la première question : les tickets marchent sans eux.
    app.state.llm = None
    app.state.graphe = None
    app.state.conversations = Conversations()
    yield
    if app.state.graphe:
        app.state.graphe.close()


def serve_frontend(app: FastAPI) -> None:
    """À appeler en dernier : toute adresse GET hors API renvoie un fichier du front ou index.html."""
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path.split("/", 1)[0] == "api":
            raise HTTPException(404)
        # Un octet nul ferait échouer resolve() : l'adresse ne désigne alors aucun fichier.
        file = DIST if "\0" in path else (DIST / path).resolve()
        if file.is_relative_to(DIST) and file.is_file():
            return FileResponse(file)
        # Les adresses du front (/tickets/3 rechargée) sont résolues par le routeur Vue.
        # no-cache : après une mise en ligne, le navigateur reprend le nouvel index.html.
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})


def create_app() -> FastAPI:
    check_startup(get_settings())  # lève ConfigError : le serveur ne démarre pas
    app = FastAPI(title="Analyse-ticket API", lifespan=lifespan)
    erreurs.installer(app)

    @app.exception_handler(sqlite3.Error)
    async def database_down(_: Request, exc: sqlite3.Error) -> JSONResponse:
        log.error("erreur SQL : %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={
                "detail": {
                    "code": "base_indisponible",
                    "message": "La base de données est injoignable. Réessaie dans un instant.",
                }
            },
        )

    public = (meta, auth)
    protected = (dashboard, tickets, emails, devis, assistant, imports)
    for module in public + protected:
        app.include_router(
            module.router,
            prefix="/api",
            dependencies=[Depends(require_account)] if module in protected else [],
        )
    if DIST.exists():
        serve_frontend(app)
    return app


app = create_app()
