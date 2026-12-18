"""db/create_account.py : création d'un compte de connexion en ligne de commande."""

import importlib.util
import sys

import pytest
from app.main import create_app
from fastapi.testclient import TestClient

from tests.conftest import REPO

spec = importlib.util.spec_from_file_location("create_account", REPO / "db" / "create_account.py")
create_account = importlib.util.module_from_spec(spec)
spec.loader.exec_module(create_account)


def run(monkeypatch, login: str, *passwords: str) -> int:
    answers = iter(passwords)
    monkeypatch.setattr(sys, "argv", ["create_account.py", login])
    monkeypatch.setattr(create_account.getpass, "getpass", lambda _prompt: next(answers))
    return create_account.main()


def login_status(login: str, password: str) -> int:
    with TestClient(create_app()) as c:
        return c.post("/api/auth/login", json={"login": login, "password": password}).status_code


def test_new_account_can_sign_in(db_path, monkeypatch):
    assert run(monkeypatch, "claire", "s3cret", "s3cret") == 0
    assert login_status("claire", "s3cret") == 200


@pytest.mark.parametrize(
    ("login", "passwords"),
    [("claire", ("s3cret", "autre")), ("claire", ("", "")), ("bruno", ("s3cret", "s3cret"))],
    ids=["mots de passe différents", "mot de passe vide", "compte existant"],
)
def test_refused_account_is_not_created(db_path, monkeypatch, capsys, login, passwords):
    assert run(monkeypatch, login, *passwords) == 1
    assert capsys.readouterr().err.startswith(("Refusé", "L'identifiant", "Le compte"))
    assert login_status(login, passwords[0]) == 401


def test_missing_database_is_not_created(tmp_path, monkeypatch):
    missing = tmp_path / "absente.db"
    monkeypatch.setenv("DATABASE_PATH", str(missing))
    assert run(monkeypatch, "claire", "x", "x") == 1
    assert not missing.exists()
