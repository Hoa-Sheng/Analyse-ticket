"""Route de l'assistant (docs/api_contrat.md §6) : questions de Bruno sur le référentiel."""
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_graphe, get_llm
from app.api.erreurs import erreur
from app.schemas.assistant import Question
from app.services import assistant, llm
from app.services.graph import Graphe

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/questions", summary="Question au référentiel, réponse sourcée")
def poser_question(demande: Question, request: Request, client: Annotated[llm.LLMClient, Depends(get_llm)],
                   graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict:
    """Pour continuer une conversation, renvoyer le `conversation_id` de la réponse précédente."""
    try:
        return assistant.poser(demande.question, demande.conversation_id, client, graphe,
                               request.app.state.conversations)
    except assistant.ConversationInconnue:
        raise erreur(404, "conversation_inconnue",
                     "Cette conversation a expiré. Repose la question pour en commencer une nouvelle.") from None
