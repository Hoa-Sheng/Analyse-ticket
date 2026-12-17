import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import dashboard, emails, meta, tickets
from app.config import check_startup, get_settings
from app.db.connection import connect, init_db
from app.services.emails import recover_interrupted

log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    conn = connect()
    try:
        recover_interrupted(conn)
    finally:
        conn.close()
    yield


def create_app() -> FastAPI:
    check_startup(get_settings())  # lève ConfigError : le serveur ne démarre pas
    app = FastAPI(title="Analyse-ticket API", lifespan=lifespan)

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

    for module in (meta, dashboard, tickets, emails):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
