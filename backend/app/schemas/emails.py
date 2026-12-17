from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Known

EmailKind = Literal["envoi_devis", "relance", "demande_info"]
EmailStatus = Literal["brouillon", "valide", "envoye", "echec", "annule"]


class Alert(BaseModel):
    level: Literal["bloquant", "attention"]
    code: str
    text: str


class EmailShort(BaseModel):
    id: int
    ticket_id: int
    kind: EmailKind
    status: EmailStatus
    recipient: str | None
    subject: str
    version: int
    sent_at: str | None
    simulated: bool


class Email(BaseModel):
    id: int
    ticket_id: int
    kind: EmailKind
    status: EmailStatus
    recipient: str | None
    subject: str
    body: str
    amount_ht: Known[float]
    tva_pct: Known[float]
    sources: list[str]
    alerts: list[Alert]
    version: int
    validated_at: str | None
    sent_at: str | None
    simulated: bool
    error: str | None


class EmailPatched(Email):
    validation_cancelled: bool


class EmailSent(Email):
    already_sent: bool


class EmailCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket_id: int
    kind: EmailKind


class EmailPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    recipient: str | None = Field(None, max_length=254)
    # Une seule ligne : un retour à la ligne dans l'objet permettrait d'ajouter un en-tête à l'email.
    subject: str | None = Field(None, max_length=300, pattern=r"^[^\r\n]*\S[^\r\n]*$")
    body: str | None = Field(None, max_length=20000, pattern=r"\S")


class EmailVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int


class EmailSend(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    recipient: str | None
    amount_ht: float | None
