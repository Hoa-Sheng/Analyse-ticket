"""Chiffres clés et graphiques de l'accueil, sur les données de démonstration (voir conftest.py)."""

import sqlite3
from pathlib import Path

import pytest


def _figures(client) -> dict:
    return {f["key"]: f for f in client.get("/api/dashboard").json()["figures"]}


def _run(db_path: Path, *statements: str) -> None:
    conn = sqlite3.connect(db_path)
    for sql in statements:
        conn.execute(sql)
    conn.commit()
    conn.close()


def test_open_quotes_and_signing_rate(client):
    figures = _figures(client)
    assert list(figures) == ["devis_en_cours", "taux_signature", "montant_en_attente"]
    assert figures["devis_en_cours"]["value"]["value"] == 11
    rate = figures["taux_signature"]
    # Tickets 19, 20 et 24 signés, 21 refusé.
    assert rate["value"]["value"] == 75 and rate["unit"] == "pct"
    assert rate["note"] == "3 signés sur 4 décidés."
    listed = client.get("/api/tickets?step=accepte&step=refuse").json()
    assert listed["total"] == 4


def test_signing_rate_is_unknown_until_a_quote_is_decided(client, db_path):
    _run(
        db_path,
        "UPDATE tickets SET step = 'en_cours' WHERE step IN ('accepte', 'refuse')",
    )
    rate = _figures(client)["taux_signature"]
    assert rate["value"]["value"] is None and rate["note"] is None
    assert "Aucun devis" in rate["value"]["missing"]["reason"]


def test_revenue_by_month_from_the_quote_date(client):
    revenue = client.get("/api/dashboard").json()["revenue_by_month"]
    assert revenue["items"] == [
        {
            "month": "2026-11",
            "signed": 3290 + 1980 + 1560,
            "awaiting": 2150 + 2150 + 2380,
        },
        {"month": "2026-12", "signed": 0, "awaiting": 1980 + 1420},
    ]
    # Le ticket 17 (envoyé, sans date) n'entre dans aucun mois ; le 18 est un doublon possible.
    assert revenue["note"] == (
        "Devis non comptés, car leur date est inconnue : 1. "
        "Doublons possibles comptés avec les autres : 1."
    )


def test_revenue_keeps_empty_months_and_leaves_out_unknown_amounts(client, db_path):
    _run(
        db_path,
        "UPDATE tickets SET date = '2027-02-03' WHERE id = 13",
        "UPDATE tickets SET amount_ht = NULL WHERE id = 14",
    )
    revenue = client.get("/api/dashboard").json()["revenue_by_month"]
    assert [(m["month"], m["awaiting"]) for m in revenue["items"]] == [
        ("2026-11", pytest.approx(2150 + 2380)),
        ("2026-12", pytest.approx(1980)),
        ("2027-01", 0),
        ("2027-02", pytest.approx(1420)),
    ]
    assert "montant est inconnu : 1." in revenue["note"]
