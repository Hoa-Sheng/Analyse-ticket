"""Base temporaire remplie avec les données de démonstration. Jour de référence : 2026-12-17.

Tickets et emails de démo (l'id de l'email est celui de son ticket) :
  11 : email brouillon prêt à valider      12 : email validé       13 : email envoyé
  15 : relance sans destinataire           16 : relance en échec   9 : demande_info brouillon
  4 : à faire        6 : en cours, TVA inconnue (Sw)        7 : en cours, TVA 20 %
  10 : info manquante, montant illisible   14, 15, 16, 18 : relances en retard
"""

import importlib.util
from collections.abc import Iterator
from pathlib import Path

import pytest
from app.main import create_app
from app.services import auth
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[2]
PASSWORD = "mot de passe de test"
spec = importlib.util.spec_from_file_location("seed_demo", REPO / "db" / "seed_demo.py")
seed_demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed_demo)


@pytest.fixture(autouse=True)
def no_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """Le .env de la machine ne change pas le résultat des tests."""
    monkeypatch.setattr("app.config.ENV_FILE", {})


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(path))
    monkeypatch.setenv("DATA_MODE", "demo")
    monkeypatch.setenv("EMAIL_MODE", "simulation")
    monkeypatch.setenv("DEMO_TODAY", "2026-12-17")
    from app.db.connection import connect, init_db

    init_db(path)
    conn = connect(path)
    seed_demo.seed(conn)
    auth.create_account(conn, "bruno", PASSWORD)
    conn.close()
    return path


def login(c: TestClient) -> TestClient:
    """Connecte bruno (compte créé par db_path) : l'API demande une session (voir test_auth.py)."""
    r = c.post("/api/auth/login", json={"login": "bruno", "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield login(c)


@pytest.fixture
def mails(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Liste des envois réellement faits (la simulation ne fait rien, on compte les appels)."""
    sent: list[int] = []
    monkeypatch.setattr("app.services.mailer.deliver", sent.append)
    return sent
