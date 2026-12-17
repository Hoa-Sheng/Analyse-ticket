from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import get_graphe
from app.clock import today
from app.config import get_settings
from app.schemas.tickets import Meta
from app.services.graph import Graphe

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=Meta)
def get_meta() -> dict[str, Any]:
    s = get_settings()
    return {
        "data_mode": s.data_mode,
        "email_mode": s.email_mode,
        "today": today().isoformat(),
    }


@router.get("/sante", summary="Vérifie que l'API et le graphe répondent")
def sante(graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict[str, str]:
    graphe.driver.verify_connectivity()  # une panne devient 503 graphe_indisponible
    return {"api": "ok", "graphe": "ok"}
