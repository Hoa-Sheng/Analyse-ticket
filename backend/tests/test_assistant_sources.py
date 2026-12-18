"""Réponse de l'assistant : texte et sources séparés, sources vérifiées contre les outils."""

import pytest
from app.services.agent import lire_reponse
from app.services.assistant import choisir_sources

TRACE = [
    {
        "outil": "taux_tva",
        "arguments": {"ref": "DEMO-1"},
        "resultat": {
            "taux_tva_pct": 10,
            "sources": [
                {"label": "Règles (démo), ligne 4", "sheet": "Règles (démo)", "row": 4},
                {"label": "Texte fictif", "sheet": None, "row": None},
            ],
        },
    }
]


@pytest.mark.parametrize(
    "contenu",
    [
        '{"reponse": "TVA à 10 %.", "sources": ["Texte fictif"]}',
        '```json\n{"reponse": "TVA à 10 %.", "sources": ["Texte fictif"]}\n```',
        '<think>je réfléchis</think>\n{"reponse": "TVA à 10 %.", "sources": ["Texte fictif"]}',
        "Voici : {\"reponse\": \"TVA à 10 %.\", \"sources\": [\"Texte fictif\"]}",
    ],
)
def test_json_lu_meme_entoure(contenu):
    assert lire_reponse(contenu) == ("TVA à 10 %.", ["Texte fictif"])


def test_texte_libre_ligne_sources_retiree():
    texte, sources = lire_reponse("TVA à 10 %.\n\nSources : Règles (démo), ligne 4 ; Texte fictif")
    assert texte == "TVA à 10 %."
    assert sources == ["Règles (démo), ligne 4", "Texte fictif"]


def test_texte_libre_sans_sources():
    assert lire_reponse("Je n'ai pas cette information.") == ("Je n'ai pas cette information.", [])


def test_sources_inventees_ecartees():
    sources = choisir_sources(TRACE, ["texte fictif", "Catalogue produits"])
    assert sources == [{"label": "Texte fictif", "sheet": None, "row": None}]


def test_aucune_source_valable_toutes_celles_des_outils():
    assert [s["label"] for s in choisir_sources(TRACE, ["Inventée"])] == [
        "Règles (démo), ligne 4",
        "Texte fictif",
    ]
    assert choisir_sources([], ["Inventée"]) == []


class FauxGraphe:
    def aujourd_hui(self):
        from datetime import date
        return date(2026, 12, 18)

    def taux_tva(self, ref, chantier=None, sw=None):
        return TRACE[0]["resultat"]


class FauxLLM:
    """Rejoue des réponses : chacune est une liste d'appels (nom, arguments) ou un texte."""

    def __init__(self, tours):
        self.tours, self.outils_recus = list(tours), []

    def chat(self, messages, tools=None, **_):
        from app.services.llm import Reply, ToolCall
        self.outils_recus = [t["function"]["name"] for t in tools or []]
        tour = self.tours.pop(0)
        if isinstance(tour, str):
            return Reply(tour, [], "faux", "m", {"role": "assistant", "content": tour})
        calls = [ToolCall(f"c{i}", nom, args) for i, (nom, args) in enumerate(tour)]
        brut = [{"id": c.id, "type": "function", "function": {"name": c.name, "arguments": "{}"}} for c in calls]
        return Reply(None, calls, "faux", "m", {"role": "assistant", "content": None, "tool_calls": brut})


def test_reponse_finale_par_l_outil_repondre():
    from app.services.agent import repondre

    faux = FauxLLM([
        [("taux_tva", {"ref": "DEMO-1"})],
        [("repondre", {"reponse": "TVA à 10 %.", "sources": ["Texte fictif"]})],
    ])
    reponse = repondre("TVA ?", faux, FauxGraphe())
    assert "repondre" in faux.outils_recus
    assert (reponse.texte, reponse.sources_citees) == ("TVA à 10 %.", ["Texte fictif"])
    assert [t["outil"] for t in reponse.outils] == ["taux_tva"]
    # Chaque appel d'outil a son résultat dans l'historique, pour la question suivante.
    ids = [c["id"] for m in reponse.historique if m["role"] == "assistant" for c in m.get("tool_calls", [])]
    assert ids == [m["tool_call_id"] for m in reponse.historique if m["role"] == "tool"]


def test_reponse_en_texte_libre_toujours_acceptee():
    from app.services.agent import repondre

    reponse = repondre("TVA ?", FauxLLM(["TVA à 10 %.\nSources : Texte fictif"]), FauxGraphe())
    assert (reponse.texte, reponse.sources_citees) == ("TVA à 10 %.", ["Texte fictif"])
