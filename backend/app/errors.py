from typing import NoReturn

from fastapi import HTTPException


def fail(status: int, code: str, message: str) -> NoReturn:
    """Erreur métier au format `{"detail": {"code", "message"}}`."""
    raise HTTPException(status_code=status, detail={"code": code, "message": message})
