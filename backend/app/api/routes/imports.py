"""Routes des imports par glisser-déposer (docs/api_contrat.md, section Imports)."""
import base64
import binascii
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_graphe, get_llm
from app.api.erreurs import erreur
from app.db.connection import get_conn
from app.schemas.imports import Facture, FactureImport, NoteImport, NoteImported
from app.services import imports, llm
from app.services.graph import Graphe
from app.services.pre_devis import ExtractionInvalide

router = APIRouter(prefix="/imports", tags=["imports"])
Conn = Annotated[sqlite3.Connection, Depends(get_conn)]

# Signatures des formats d'image lus par Tesseract.
IMAGES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")


def _deja(error: imports.DejaImporte):
    if error.kind == "note":
        return erreur(409, "deja_importe", f"Cette note est déjà importée : devis {error.reference or ''}".strip() + ".",
                      ticket_id=error.existing_id)
    return erreur(409, "deja_importe", "Cette facture est déjà importée.", invoice_id=error.existing_id)


@router.post("/notes", response_model=NoteImported, status_code=201,
             summary="Note de chantier → nouveau devis, note brute gardée")
def importer_note(body: NoteImport, conn: Conn, client: Annotated[llm.LLMClient, Depends(get_llm)],
                  graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict:
    if not body.text.strip():
        raise erreur(422, "note_vide", "Le fichier ne contient aucun texte.")
    try:
        return imports.importer_note(conn, body.filename, body.text, client, graphe)
    except imports.DejaImporte as error:
        raise _deja(error) from None
    except ExtractionInvalide:
        raise erreur(502, "extraction_illisible",
                     "La note n'a pas pu être lue automatiquement. Réessaie dans un instant.") from None


@router.post("/factures", response_model=Facture, status_code=201,
             summary="Facture fournisseur scannée → lue par OCR et enregistrée, sans LLM")
def importer_facture(body: FactureImport, conn: Conn) -> dict:
    try:
        image = base64.b64decode(body.content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise erreur(422, "fichier_illisible", "Le fichier envoyé n'est pas lisible.") from None
    if not image.startswith(IMAGES):
        raise erreur(415, "format_non_pris_en_charge", "Seules les images JPEG et PNG sont acceptées.")
    try:
        return imports.importer_facture(conn, body.filename, image)
    except imports.DejaImporte as error:
        raise _deja(error) from None
    except imports.OcrIndisponible:
        raise erreur(503, "ocr_indisponible",
                     "La lecture des factures n'est pas installée sur ce serveur (Tesseract).") from None


@router.get("/factures", response_model=list[Facture], summary="Factures fournisseurs importées, les plus récentes d'abord")
def lister_factures(conn: Conn) -> list[dict]:
    return imports.list_factures(conn)
