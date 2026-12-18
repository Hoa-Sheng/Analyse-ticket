"""Date du jour, remplaçable dans les tests (monkeypatch de `today`)."""

from datetime import UTC, date, datetime

from app.config import get_settings


def today() -> date:
    settings = get_settings()
    if settings.data_mode == "demo" and settings.demo_today:
        return date.fromisoformat(settings.demo_today)
    return date.today()


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
