import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.db.connection import get_conn
from app.schemas.tickets import Dashboard
from app.services import dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=Dashboard)
def get_dashboard(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
) -> dict[str, Any]:
    return dashboard.get_dashboard(conn)
