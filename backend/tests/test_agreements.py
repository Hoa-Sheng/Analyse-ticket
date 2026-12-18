"""Accords-cadres fournisseurs : état, remise et ce que le pré-devis en dit (regles.etat_accord).

Priorité des tests (CONVENTIONS_CODE.md §6) : l'application des accords touche au prix.
"""

from datetime import date, timedelta

import pytest
from app.services.pre_devis import conditions_accord
from app.services.regles import etat_accord

TODAY = date(2026, 12, 17)


def agreement(days_left=60, active=True, demo=False, included=True) -> dict:
    return {
        "fournisseur": "Kline", "actif": active, "date_fin": TODAY + timedelta(days=days_left),
        "remise_pct": 8.0, "donnees_demo": demo, "remise_incluse_prix_achat": included,
        "feuille": "Accords_Fournisseurs", "ligne": 3,
    }  # fmt: skip


@pytest.mark.parametrize(
    ("days_left", "active", "state"),
    [(60, True, "actif"), (0, True, "actif"), (-1, True, "expire"), (60, False, "inactif")],
)
def test_state_depends_on_end_date_and_active_flag(days_left, active, state):
    result = etat_accord(agreement(days_left, active), TODAY)
    assert (result["etat"], result["jours_restants"]) == (state, days_left)
    assert result["date_fin"] == (TODAY + timedelta(days=days_left)).isoformat()
    assert result["sources"] == [
        {"label": "Accords_Fournisseurs, ligne 3", "sheet": "Accords_Fournisseurs", "row": 3}
    ]


@pytest.mark.parametrize(("days_left", "soon"), [(30, True), (31, False), (-1, False)])
def test_expiry_warning_only_for_active_agreements_within_30_days(days_left, soon):
    assert etat_accord(agreement(days_left), TODAY)["expire_sous_30_jours"] is soon


@pytest.mark.parametrize(("days_left", "active"), [(-1, True), (60, False)])
def test_unusable_agreement_gives_no_discount(days_left, active):
    assert "hors accord" in etat_accord(agreement(days_left, active), TODAY)["consigne"]


def test_discount_is_never_computed_when_its_inclusion_is_unknown():
    assert "À VALIDER PAR BRUNO" in etat_accord(agreement(included=None), TODAY)["consigne"]
    assert "consigne" not in etat_accord(agreement(included=True), TODAY)


def test_demo_agreement_is_flagged():
    assert "démo" in etat_accord(agreement(demo=True), TODAY)["avertissement"]
    assert "avertissement" not in etat_accord(agreement(), TODAY)


def _product(internal=False, agreements=()) -> dict:
    return {"fournisseur": {"nom": "Kline", "interne": internal}, "accords": list(agreements)}


def test_quote_lines_say_which_agreement_applies():
    assert conditions_accord(_product(internal=True), TODAY) == [
        "Fabrication interne : pas d'accord nécessaire"
    ]
    assert conditions_accord(_product(), TODAY) == ["Hors accord : aucun accord-cadre"]
    assert conditions_accord(_product(agreements=[agreement(-1)]), TODAY) == [
        "Hors accord : accord Kline expire"
    ]
    assert conditions_accord(_product(agreements=[agreement(60)]), TODAY) == [
        "Accord Kline actif, remise 8 % (non appliquée : inclusion dans le prix d'achat à valider)"
    ]


def test_quote_line_warns_of_a_soon_expiring_demo_agreement():
    (text,) = conditions_accord(_product(agreements=[agreement(10, demo=True)]), TODAY)
    assert text.endswith(", expire dans 10 jours · donnée de démo")
