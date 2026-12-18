import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import erreurs
from app.api.deps import require_account
from app.api.routes import assistant, auth, dashboard, devis, emails, meta, tickets
from app.config import check_startup, get_settings
from app.db.connection import connect, init_db
from app.services.assistant import Conversations
from app.services.emails import recover_interrupted

log = logging.getLogger("app")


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
    protected = (dashboard, tickets, emails, devis, assistant)
    for module in public + protected:
        app.include_router(
            module.router,
            prefix="/api",
            dependencies=[Depends(require_account)] if module in protected else [],
        )
    return app


app = create_app()
