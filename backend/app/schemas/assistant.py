"""Schémas de l'assistant (docs/api_contrat.md §6)."""
from pydantic import BaseModel, Field


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1_000)
    ticket_id: int | str | None = Field(default=None, description="Pas encore utilisé : les tickets vivront dans SQL")
    conversation_id: str | None = Field(default=None, description="Renvoyé par la réponse précédente")
