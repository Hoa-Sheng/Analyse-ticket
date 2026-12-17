from typing import Any

from fastapi import APIRouter

from app.clock import today
from app.config import get_settings
from app.schemas.tickets import Meta

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=Meta)
def get_meta() -> dict[str, Any]:
    s = get_settings()
    return {
        "data_mode": s.data_mode,
        "email_mode": s.email_mode,
        "today": today().isoformat(),
    }
