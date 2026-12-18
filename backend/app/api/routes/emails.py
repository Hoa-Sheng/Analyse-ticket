import sqlite3
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.db.connection import get_conn
from app.errors import fail
from app.schemas.emails import (
    Email,
    EmailCreate,
    EmailPatch,
    EmailPatched,
    EmailSend,
    EmailSent,
    EmailStatus,
    EmailVersion,
)
from app.services import emails

router = APIRouter(tags=["emails"])
Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


@router.get("/emails", response_model=list[Email])
def list_emails(
    conn: Conn,
    status: EmailStatus | None = None,
    ticket_id: Annotated[int | None, Query()] = None,
) -> list[dict[str, Any]]:
    return emails.list_emails(conn, status, ticket_id)


@router.get("/emails/{email_id}", response_model=Email)
def get_email(email_id: int, conn: Conn) -> dict[str, Any]:
    return emails.get_email(conn, email_id)


@router.post("/emails", response_model=Email, status_code=201)
def create_email(body: EmailCreate, conn: Conn) -> dict[str, Any]:
    return emails.create_email(conn, body.ticket_id, body.kind)


@router.patch("/emails/{email_id}", response_model=EmailPatched)
def patch_email(email_id: int, body: EmailPatch, conn: Conn) -> dict[str, Any]:
    changes = {f: getattr(body, f) for f in body.model_fields_set if f != "version"}
    if changes.get("subject", "x") is None or changes.get("body", "x") is None:
        fail(422, "champ_vide", "L'objet et le corps ne peuvent pas être vides.")
    return emails.patch_email(conn, email_id, body.version, changes)


@router.post("/emails/{email_id}/validate", response_model=Email)
def validate_email(email_id: int, body: EmailVersion, conn: Conn) -> dict[str, Any]:
    return emails.validate_email(conn, email_id, body.version)


@router.post("/emails/{email_id}/send", response_model=EmailSent)
def send_email(email_id: int, body: EmailSend, conn: Conn) -> dict[str, Any]:
    return emails.send_email(
        conn, email_id, body.version, body.recipient, body.amount_ht
    )


@router.post("/emails/{email_id}/cancel", response_model=Email)
def cancel_email(email_id: int, body: EmailVersion, conn: Conn) -> dict[str, Any]:
    return emails.cancel_email(conn, email_id, body.version)
