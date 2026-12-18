"""Outils du graphe (services/graph.py) sur un faux pilote Neo4j : la logique Python, sans base."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from app.services.agent import executer
from app.services.graph import OUTILS, Graphe, natif

TODAY = date(2026, 12, 17)


class FakeDriver:
    """Renvoie les lignes de la première clé contenue dans la requête Cypher, [] sinon."""

    def __init__(self, answers: list[tuple[str, list[dict]]]):
        self.answers, self.calls = answers, []

    def execute_query(self, query, params, **options):
        self.calls.append((params, options))
        rows = next((rows for key, rows in self.answers if key in query), [])
        return [SimpleNamespace(data=lambda row=row: row) for row in rows], None, None


def graph(*answers: tuple[str, list[dict]]) -> Graphe:
    return Graphe(FakeDriver(list(answers)), aujourd_hui=lambda: TODAY)


class Neo4jDate:
    def __init__(self, value: date):
        self.value = value

    def to_native(self) -> date:
        return self.value


CATALOG = "p.ref AS ref"
PRODUCTS = [
    {"ref": "KL-FEN-ALU-01", "designation": "Fenêtre aluminium", "categorie": "Fenêtres Alu", "fournisseur": "Kline"},
    {"ref": "BO-PORTE-01", "designation": "Porte d'entrée chêne", "categorie": "Portes d'entrée", "fournisseur": "Bois"},
]  # fmt: skip


def test_neo4j_dates_become_python_dates():
    assert natif({"a": [Neo4jDate(TODAY)], "b": 1}) == {"a": [TODAY], "b": 1}
    g = graph(("RETURN", [{"d": Neo4jDate(TODAY)}]))
    assert g._lire("RETURN 1", x=2) == [{"d": TODAY}]
    assert g.driver.calls == [({"x": 2}, {"database_": None, "routing_": "r"})]


@pytest.mark.parametrize("words", ["FENETRE", "kl-fen", "fenêtre alu"])
def test_search_ignores_accents_case_and_dashes(words):
    found = graph((CATALOG, PRODUCTS)).chercher_produits(words)
    assert ([p["ref"] for p in found["produits"]], found["note"]) == (["KL-FEN-ALU-01"], None)


def test_search_keeps_only_the_best_matches():
    found = graph((CATALOG, PRODUCTS)).chercher_produits("porte chene alu")
    assert [p["ref"] for p in found["produits"]] == ["BO-PORTE-01"]


@pytest.mark.parametrize("words", ["xyz", "a"])
def test_search_without_match_shows_the_whole_catalog(words):
    found = graph((CATALOG, PRODUCTS)).chercher_produits(words)
    assert found["produits"] == PRODUCTS
    assert "Aucun produit ne correspond" in found["note"]


def _product_row(internal=False, agreements=()) -> dict:
    return {
        "produit": {"ref": "P1", "feuille": "Catalogue", "ligne": 7}, "categorie": "Fenêtres Alu",
        "fournisseur": {"nom": "Kline", "interne": internal}, "source_catalogue": "Fiche Kline 2026",
        "accords": list(agreements), "evaluations": [],
    }  # fmt: skip


def _agreement(days_left: int) -> dict:
    return {
        "fournisseur": "Kline", "actif": True, "date_fin": TODAY + timedelta(days=days_left),
        "remise_pct": 8.0, "donnees_demo": True, "remise_incluse_prix_achat": None,
    }  # fmt: skip


PRODUCT = "p.ref = $ref"


@pytest.mark.parametrize("tool", ["fiche_produit", "taux_tva", "temps_pose"])
def test_unknown_product_is_never_invented(tool):
    answer = getattr(graph(), tool)("NOPE")
    assert "introuvable" in answer["erreur"]
    assert "chercher_produits" in answer["consigne"]


def test_product_sheet_cites_its_sources_and_agreements():
    sheet = graph((PRODUCT, [_product_row(agreements=[_agreement(10)])])).fiche_produit("P1")
    assert [s["label"] for s in sheet["sources"]] == ["Catalogue, ligne 7", "Fiche Kline 2026"]
    assert [(a["etat"], a["jours_restants"]) for a in sheet["accords"]] == [("actif", 10)]


@pytest.mark.parametrize(
    ("internal", "text"),
    [(True, "Fabrication interne : pas d'accord nécessaire."), (False, "Aucun accord-cadre : hors accord.")],
)
def test_product_without_agreement(internal, text):
    assert graph((PRODUCT, [_product_row(internal)])).fiche_produit("P1")["accords"] == text


def test_unknown_rule_lists_the_existing_ones():
    g = graph(("{code: $code}", []), ("RETURN r.code AS code", [{"code": "RGE-1"}, {"code": "TVA-1"}]))
    assert g.fiche_regle("X")["regles_existantes"] == ["RGE-1", "TVA-1"]


def test_whole_referential_groups_rules_by_category():
    g = graph(
        ("ORDER BY produit.ref", [{"produit": {"ref": "P1"}}]),
        ("ORDER BY categorie, regle.code", [
            {"categorie": "Fenêtres Alu", "regle": {"code": "A"}},
            {"categorie": "Fenêtres Alu", "regle": {"code": "B"}},
            {"categorie": "Baies Vitrées", "regle": {"code": "C"}},
        ]),
    )  # fmt: skip
    ref = g.referentiel()
    assert ref["produits"] == [{"produit": {"ref": "P1"}}]
    assert {cat: [r["regle"]["code"] for r in rules] for cat, rules in ref["regles_par_categorie"].items()} == {
        "Fenêtres Alu": ["A", "B"],
        "Baies Vitrées": ["C"],
    }


def test_agreements_expiring_soon():
    rows = [{"a": _agreement(d)} for d in (10, 60, -5)]
    g = graph(("(a:AccordCadre) RETURN a", rows))
    assert len(g.accords_fournisseurs()["accords"]) == 3
    soon = g.accords_fournisseurs(expire_sous_jours=30)
    assert [a["jours_restants"] for a in soon["accords"]] == [10]
    assert soon["date_du_jour"] == "2026-12-17"


def test_missing_settings_are_reported_before_any_connection():
    with pytest.raises(ConnectionError, match="NEO4J_URI et NEO4J_PASSWORD"):
        Graphe.depuis_env({"NEO4J_URI": "neo4j://localhost:7687"})


def test_every_tool_given_to_the_llm_exists():
    for tool in OUTILS:
        assert callable(getattr(Graphe, tool["function"]["name"], None)), tool["function"]["name"]
    answer = executer(graph(), "supprimer_tout", {})
    assert "inconnu" in answer["erreur"]
    assert "chercher_produits" in answer["outils_disponibles"]
