"""Pannes : l'API répond un message clair du contrat, jamais une trace technique."""

import sqlite3

import pytest
from app.api.deps import get_graphe
from app.services import llm


def code(response) -> str:
    return response.json()["detail"]["code"]


@pytest.mark.parametrize(
    ("path", "body"),
    [("/api/assistant/questions", {"question": "TVA ?"}), ("/api/pre-devis", {"notes": "baie 240"})],
)
def test_llm_not_configured_is_a_clear_503(client, monkeypatch, path, body):
    monkeypatch.setattr(llm, "read_env", lambda *_: {})
    client.app.dependency_overrides[get_graphe] = object
    response = client.post(path, json=body)
    client.app.dependency_overrides.clear()
    assert (response.status_code, code(response)) == (503, "llm_indisponible")


def _dashboard_raises(monkeypatch, error: Exception) -> None:
    def fail(_conn):
        raise error

    monkeypatch.setattr("app.services.dashboard.get_dashboard", fail)


def test_unexpected_bug_hides_its_details(client, monkeypatch):
    _dashboard_raises(monkeypatch, RuntimeError("chemin C:/secret"))
    response = client.get("/api/dashboard")
    assert (response.status_code, code(response)) == (500, "erreur_interne")
    assert "secret" not in response.text


def test_database_down_is_a_503(client, monkeypatch):
    _dashboard_raises(monkeypatch, sqlite3.OperationalError("database is locked"))
    response = client.get("/api/dashboard")
    assert (response.status_code, code(response)) == (503, "base_indisponible")
    assert "locked" not in response.text
