"""Tests des comptes, des sessions et du front servi par l'API, sur une base temporaire.

Usage : python -m pytest backend -q
"""

import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from app.db.connection import connect
from app.main import DIST, create_app
from app.services import auth
from fastapi.testclient import TestClient

PASSWORD = "mot de passe de test"


def code(response) -> str:
    return response.json()["detail"]["code"]


class Comptes(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))
        # NEO4J_PASSWORD vide : /api/sante répond 503 tout de suite, sans chercher Neo4j.
        env = {
            "DATABASE_PATH": str(Path(tmp) / "test.db"),
            "EMAIL_MODE": "simulation",
            "NEO4J_PASSWORD": "",
        }
        self.enterContext(mock.patch.dict(os.environ, env))
        self.client = self.enterContext(TestClient(create_app()))  # lifespan : init_db
        self.conn = self.enterContext(closing(connect()))
        auth.create_account(self.conn, "bruno", PASSWORD)

    def login(self, login="bruno", password=PASSWORD):
        return self.client.post(
            "/api/auth/login", json={"login": login, "password": password}
        )

    def test_identifiants_faux(self):
        for login, password in (("bruno", "faux"), ("inconnu", PASSWORD)):
            r = self.login(login, password)
            self.assertEqual((r.status_code, code(r)), (401, "identifiants_invalides"))
            self.assertNotIn("session", r.cookies)

    def test_connexion_ouvre_les_routes_protegees(self):
        r = self.login()
        self.assertEqual((r.status_code, r.json()), (200, {"login": "bruno"}))
        self.assertIn("httponly", r.headers["set-cookie"].lower())
        self.assertEqual(self.client.get("/api/auth/me").json(), {"login": "bruno"})
        self.assertEqual(self.client.get("/api/dashboard").status_code, 200)

    def test_sans_session(self):
        for path in ("/api/auth/me", "/api/dashboard", "/api/tickets/1"):
            r = self.client.get(path)
            self.assertEqual((r.status_code, code(r)), (401, "non_connecte"), path)

    def test_session_expiree(self):
        self.login()
        self.conn.execute(
            "UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'"
        )
        self.assertEqual(code(self.client.get("/api/auth/me")), "non_connecte")

    def test_deconnexion(self):
        token = self.login().cookies["session"]
        r = self.client.post("/api/auth/logout")
        self.assertEqual((r.status_code, r.json()), (200, {}))
        self.assertNotIn("session", self.client.cookies)
        # Le jeton gardé ailleurs ne sert plus : la session est effacée côté serveur.
        r = self.client.get("/api/auth/me", headers={"Cookie": f"session={token}"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)

    def test_routes_publiques(self):
        self.assertEqual(self.client.get("/api/meta").status_code, 200)
        self.assertNotEqual(self.client.get("/api/sante").status_code, 401)

    def test_compte_refuse(self):
        for login, password in (("bruno", "autre"), (" ", "x"), ("alice", "")):
            with self.assertRaises(ValueError):
                auth.create_account(self.conn, login, password)

    @unittest.skipUnless(DIST.exists(), "front non compilé (npm run build)")
    def test_front_compile(self):
        index = (DIST / "index.html").read_text(encoding="utf-8")
        # frontend/package.json existe : sans la garde, %2e%2e (« .. ») le servirait.
        for path in ("/", "/tickets/3", "/%2e%2e/package.json", "/a%00b"):
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.text), (200, index), path)
        self.assertNotEqual(self.client.get("/favicon.svg").text, index)
        r = self.client.get("/api/inconnue")
        self.assertEqual((r.status_code, r.json()), (404, {"detail": "Not Found"}))


if __name__ == "__main__":
    unittest.main()
