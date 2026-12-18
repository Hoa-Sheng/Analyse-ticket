from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")

Step = Literal[
    "a_clarifier",
    "a_faire",
    "en_cours",
    "info_manquante",
    "a_valider",
    "envoye",
    "accepte",
    "refuse",
]
IssueKind = Literal["doublon", "date", "montant", "tva", "statut"]


class Choice(BaseModel):
    label: str
    value: Any


class Missing(BaseModel):
    information: str
    reason: str
    question: str
    input: Literal["choix", "nombre", "texte"]
    choices: list[Choice] = Field(default_factory=list)


class Known(BaseModel, Generic[T]):
    """Valeur qui peut manquer : `value` vaut null si elle est inconnue, jamais 0."""

    value: T | None = None
    raw: str | None = None
    missing: Missing | None = None
