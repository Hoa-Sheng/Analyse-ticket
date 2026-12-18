import sqlite3
from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import graphe_si_besoin
from app.db.connection import get_conn
from app.schemas.common import IssueKind, Step
from app.schemas.tickets import TicketDetail, TicketPage, TicketPatch
from app.services import tickets
from app.services.graph import Graphe

router = APIRouter(tags=["tickets"])
Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


@router.get("/tickets", response_model=TicketPage)
def list_tickets(
    conn: Conn,
    step: Annotated[list[Step] | None, Query()] = None,
    client: Annotated[str | None, Query(max_length=200)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    overdue: bool | None = None,
    issue: IssueKind | None = None,
    sort: Literal["urgence", "date"] = "urgence",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    filters = {
        "step": step,
        "client": client,
        "q": q,
        "overdue": overdue,
        "issue": issue,
    }
    return tickets.list_tickets(conn, filters, sort, page, page_size)


@router.get("/tickets/{ticket_id}", response_model=TicketDetail)
def get_ticket(ticket_id: int, conn: Conn) -> dict[str, Any]:
    return tickets.get_ticket(conn, ticket_id)


@router.patch("/tickets/{ticket_id}", response_model=TicketDetail)
def patch_ticket(
    ticket_id: int,
    body: TicketPatch,
    conn: Conn,
    graphe: Annotated[Callable[[], Graphe | None], Depends(graphe_si_besoin)],
) -> dict[str, Any]:
    return tickets.patch_ticket(conn, ticket_id, body, graphe)
