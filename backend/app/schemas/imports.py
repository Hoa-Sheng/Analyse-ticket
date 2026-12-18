"""Schémas des imports par glisser-déposer (docs/api_contrat.md, section Imports)."""
from typing import Literal

from pydantic import BaseModel, Field

# Limites de taille : une note du pack fait moins de 2 ko, un scan moins de 1 Mo.
NOTE_MAX_CHARS = 10_000
IMAGE_MAX_BYTES = 8 * 1024 * 1024


class NoteImport(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    text: str = Field(min_length=1, max_length=NOTE_MAX_CHARS, description="Texte de la note (UTF-8)")


class FactureImport(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=IMAGE_MAX_BYTES * 4 // 3 + 4,
                                description="Image JPEG ou PNG encodée en base64")


class NoteImported(BaseModel):
    ticket_id: int
    reference: str
    step: Literal["a_faire", "info_manquante"]
    client: str | None
    subject: str
    lines: int
    lines_priced: int
    questions: int
    to_clarify: list[str]


class FactureLine(BaseModel):
    rank: int
    product_ref: str | None
    label: str
    quantity: int | None
    quantity_raw: str | None
    quantity_computed: bool
    unit_price_ht: float | None


class Facture(BaseModel):
    id: int
    filename: str
    number: str | None
    supplier: str | None
    invoice_date: str | None
    client: str | None
    total_ht: float | None
    tva_pct: float | None
    tva_amount: float | None
    total_ttc: float | None
    mention: str | None
    to_check: list[str]
    imported_at: str
    lines: list[FactureLine]
