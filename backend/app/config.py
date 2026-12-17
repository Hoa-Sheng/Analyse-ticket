"""Configuration : variables d'environnement seulement (aucun fichier .env lu ici)."""

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    """Configuration invalide : le serveur refuse de démarrer."""


@dataclass(frozen=True)
class Settings:
    database_path: Path
    data_mode: str
    email_mode: str
    smtp_allowed_recipients: tuple[str, ...]
    app_password: str | None
    demo_today: str | None


def get_settings() -> Settings:
    recipients = os.environ.get("SMTP_ALLOWED_RECIPIENTS", "")
    return Settings(
        database_path=Path(
            os.environ.get("DATABASE_PATH") or REPO_ROOT / "db" / "local.db"
        ),
        data_mode=os.environ.get("DATA_MODE", "demo"),
        email_mode=os.environ.get("EMAIL_MODE", "simulation"),
        smtp_allowed_recipients=tuple(
            r.strip() for r in recipients.split(",") if r.strip()
        ),
        app_password=os.environ.get("APP_PASSWORD") or None,
        demo_today=os.environ.get("DEMO_TODAY") or None,
    )


def check_startup(settings: Settings) -> None:
    """Refuse de démarrer sur une configuration dangereuse ou incomplète."""
    if settings.data_mode not in ("demo", "reel"):
        raise ConfigError("DATA_MODE doit valoir 'demo' ou 'reel'.")
    if settings.email_mode not in ("simulation", "smtp"):
        raise ConfigError("EMAIL_MODE doit valoir 'simulation' ou 'smtp'.")
    if settings.email_mode == "smtp":
        if not settings.smtp_allowed_recipients:
            raise ConfigError(
                "EMAIL_MODE=smtp exige SMTP_ALLOWED_RECIPIENTS (liste des destinataires autorisés)."
            )
        if not settings.app_password:
            raise ConfigError("EMAIL_MODE=smtp exige APP_PASSWORD (accès protégé).")
        raise ConfigError(
            "EMAIL_MODE=smtp n'est pas encore disponible : l'envoi réel et l'accès protégé ne sont pas construits."
        )
