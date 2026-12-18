import sys

import pytest
from app.config import ConfigError
from app.main import create_app

from tests.conftest import seed_demo


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({}, "SMTP_ALLOWED_RECIPIENTS"),
        ({"SMTP_ALLOWED_RECIPIENTS": "a@example.com"}, "APP_PASSWORD"),
        (
            {"SMTP_ALLOWED_RECIPIENTS": "a@example.com", "APP_PASSWORD": "x"},
            "pas encore disponible",
        ),
    ],
)
def test_smtp_mode_refuses_to_start(monkeypatch, env, message):
    monkeypatch.setenv("EMAIL_MODE", "smtp")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(ConfigError, match=message):
        create_app()


def test_invalid_modes_refuse_to_start(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "prod")
    with pytest.raises(ConfigError):
        create_app()


def test_demo_today_only_in_demo_mode(monkeypatch):
    from app.clock import today

    monkeypatch.setenv("DEMO_TODAY", "2026-01-02")
    assert today().isoformat() == "2026-01-02"
    monkeypatch.setenv("DATA_MODE", "reel")
    assert today().isoformat() != "2026-01-02"


@pytest.mark.parametrize("options", [[], ["--reset"]])
def test_seed_refused_outside_demo_mode(db_path, monkeypatch, options):
    monkeypatch.setenv("DATA_MODE", "reel")
    monkeypatch.setattr(sys, "argv", ["seed_demo.py", *options])
    assert seed_demo.main() == 1
    assert db_path.exists()


def test_seed_reset_recreates_demo_file(db_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["seed_demo.py", "--reset"])
    assert seed_demo.main() == 0
    assert db_path.exists()


def test_env_file_is_used_but_environment_wins(monkeypatch):
    from app.config import REPO_ROOT, get_settings

    for name in ("DATABASE_PATH", "DATA_MODE", "EMAIL_MODE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        "app.config.ENV_FILE",
        {"DATABASE_PATH": "db/reel.db", "DATA_MODE": "reel", "EMAIL_MODE": ""},
    )
    settings = get_settings()
    assert settings.database_path == REPO_ROOT / "db" / "reel.db"
    assert (settings.data_mode, settings.email_mode) == ("reel", "simulation")
    monkeypatch.setenv("DATA_MODE", "demo")
    assert get_settings().data_mode == "demo"
