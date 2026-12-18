"""Pré-devis et assistant de bout en bout, avec un faux graphe et un faux LLM. Produits et prix inventés."""

import json
from datetime import date
from types import SimpleNamespace

import pytest
from app.api.deps import get_graphe, get_llm
from app.db.connection import fold
from app.schemas.pre_devis import Chantier
from app.services import llm, regles
from app.services.agent import executer
from app.services.pre_devis import contexte_de

CONDITIONS = {
    "local_professionnel": ("Local professionnel", "local_professionnel", "=", True),
    "logement_moins_2_ans": ("Logement de moins de 2 ans", "age_logement_ans", "<", 2),
    "logement_plus_2_ans": ("Logement de 2 ans ou plus", "age_logement_ans", ">=", 2),
    "depose_integrale": ("Dépose intégrale", "depose_integrale", "=", True),
    "etage_sans_ascenseur": (
        "2e étage ou plus sans ascenseur",
        "etage_sans_ascenseur",
        "=",
        True,
    ),
}


def _rule(code: str, logic: str, conditions: list[str], **fields) -> dict:
    keys = ("code", "libelle", "attribut", "operateur", "valeur")
    return {
        "regle": {
            "code": code,
            "logique_conditions": logic,
            "feuille": "Règles (démo)",
            "ligne": 4,
        }
        | fields,
        "conditions": [
            dict(zip(keys, (c, *CONDITIONS[c]), strict=True)) for c in conditions
        ],
        "source": "Texte fictif",
    }


RULES = [
    _rule(
        "DEMO-TVA-20",
        "OU",
        ["local_professionnel", "logement_moins_2_ans"],
        priorite=1,
        taux_tva_pct=20.0,
    ),
    _rule(
        "DEMO-TVA-10",
        "ET",
        ["logement_plus_2_ans"],
        priorite=2,
        taux_tva_pct=10.0,
        mention_obligatoire="Attestation de TVA à taux réduit à fournir.",
    ),
    _rule("DEMO-MAJ-DEPOSE", "ET", ["depose_integrale"], majoration_temps_pose_pct=35),
    _rule(
        "DEMO-MAJ-ETAGE", "ET", ["etage_sans_ascenseur"], majoration_temps_pose_pct=20
    ),
]


def _product(
    ref: str,
    name: str,
    category: str,
    price: float,
    hours: float,
    width: float,
    height: float,
) -> dict:
    return {
        "produit": {
            "ref": ref, "designation": name, "prix_vente_base_ht": price, "temps_pose_h": hours,
            "taux_horaire_pose_ht": 50.0, "largeur_cm": width, "hauteur_cm": height, "feuille": "Catalogue (démo)",
            "ligne": 7,
        },
        "categorie": category,
        "fournisseur": {"nom": "Fournisseur Démo", "interne": False},
        "source_catalogue": "Catalogue fictif 2026",
        "accords": [],
        "evaluations": [],
    }  # fmt: skip


class FakeGraph:
    def referentiel(self) -> dict:
        return {
            "produits": [
                _product(
                    "DEMO-BAIE-240",
                    "Baie coulissante alu 2 vantaux 240",
                    "Baies Vitrées",
                    1800,
                    6,
                    240,
                    215,
                ),
                _product(
                    "DEMO-BAIE-300",
                    "Baie coulissante alu 3 vantaux 300",
                    "Baies Vitrées",
                    2600,
                    8,
                    300,
                    215,
                ),
                _product(
                    "DEMO-VR-ELEC",
                    "Volet roulant motorisé",
                    "Volets Roulants",
                    420,
                    2,
                    120,
                    130,
                ),
                _product(
                    "DEMO-VR-SOL",
                    "Volet roulant solaire",
                    "Volets Roulants",
                    560,
                    1.5,
                    120,
                    130,
                ),
            ],
            "regles_par_categorie": {"Baies Vitrées": RULES, "Volets Roulants": RULES},
        }

    def aujourd_hui(self) -> date:
        return date(2026, 12, 17)


EXTRACTION = {
    "client": "Famille Delmas",
    "chantier": {"annee_construction": 1978},
    "items": [
        {"description": "Baie 240 alu du salon", "room": "Salon", "type": "baie", "material": "alu", "quantity": 1,
         "width_cm": 240, "depose_integrale": True},
        {"description": "Volets roulants électriques", "type": "volet_roulant", "motorisation": "electrique",
         "quantity": 3, "depose_integrale": False},
    ],
    "to_clarify": ["Couleur des volets non précisée"],
    "off_quote": ["Budget évoqué : 8 000 €"],
}  # fmt: skip


class FakeLlm:
    content = json.dumps(EXTRACTION)

    def chat(self, messages, **_):
        if isinstance(self.content, Exception):
            raise self.content
        return SimpleNamespace(content=self.content)


@pytest.fixture
def fake_llm(client):
    fake = FakeLlm()
    client.app.dependency_overrides[get_llm] = lambda: fake
    client.app.dependency_overrides[get_graphe] = FakeGraph
    yield fake
    client.app.dependency_overrides.clear()


def test_notes_become_a_draft_without_guessing(client, fake_llm):
    quote = client.post("/api/pre-devis", json={"notes": "baie 240, 3 VR"}).json()
    assert (quote["status"], quote["validated"]) == ("brouillon", False)
    assert [line["selected_ref"] for line in quote["lines"]] == [
        "DEMO-BAIE-240",
        "DEMO-VR-ELEC",
    ]
    assert quote["chantier"]["age_logement_ans"]["value"] == 48
    # Local professionnel et étage inconnus : aucun total, et les questions sont posées.
    assert (
        quote["totals"]["complete"] is False and quote["totals"]["amount_ttc"] is None
    )
    assert {m["information"] for m in quote["missing"]} == {
        "local_professionnel",
        "etage_sans_ascenseur",
    }


def test_recalculation_after_answers_and_choice(client, fake_llm):
    extraction = client.post("/api/pre-devis", json={"notes": "x"}).json()["extraction"]
    extraction["chantier"] |= {
        "local_professionnel": False,
        "etage_sans_ascenseur": False,
    }
    volets = extraction["items"][1]["id"]
    quote = client.post(
        "/api/pre-devis/recalcul",
        json={"extraction": extraction, "choices": {volets: "DEMO-VR-SOL"}},
    ).json()
    # Baie : 1800 + 6 h × 1,35 × 50 = 2205. Volets : (560 + 1,5 h × 50) × 3 = 1905.
    assert [line["amount_ht"] for line in quote["lines"]] == [2205, 1905]
    assert quote["lines"][1]["selected_by"] == "bruno"
    assert quote["totals"]["amount_ht"] == 4110
    assert quote["totals"]["tva_by_rate"] == [
        {"rate_pct": 10, "base_ht": 4110, "amount": 411}
    ]
    assert quote["totals"]["amount_ttc"] == 4521


def test_unreadable_answer_and_quota_are_explained(client, fake_llm):
    fake_llm.content = "pas du JSON"
    reply = client.post("/api/pre-devis", json={"notes": "x"})
    assert (reply.status_code, reply.json()["detail"]["code"]) == (
        502,
        "extraction_illisible",
    )
    error = llm.AllProvidersFailed([])
    error.errors = [SimpleNamespace(retry_after=12.3)]
    fake_llm.content = error
    reply = client.post("/api/pre-devis", json={"notes": "x"})
    assert (reply.status_code, reply.headers["Retry-After"]) == (429, "13")


def test_unknown_conversation(client, fake_llm):
    reply = client.post(
        "/api/assistant/questions",
        json={"question": "TVA ?", "conversation_id": "perdue"},
    )
    assert (reply.status_code, reply.json()["detail"]["code"]) == (
        404,
        "conversation_inconnue",
    )


def test_tickets_work_without_llm_nor_graph(client, monkeypatch):
    monkeypatch.setattr(llm, "read_env", lambda *_: {})
    monkeypatch.setattr("app.services.graph.read_env", lambda *_: {})
    assert client.get("/api/tickets").status_code == 200
    reply = client.get("/api/sante")
    assert (reply.status_code, reply.json()["detail"]["code"]) == (
        503,
        "graphe_indisponible",
    )


def _quote(api, fake_llm, **content):
    fake_llm.content = json.dumps(EXTRACTION | content)
    reply = api.post("/api/pre-devis", json={"notes": "x"})
    assert reply.status_code == 200
    return reply.json()


def test_unknown_quantity_blocks_the_total(client, fake_llm):
    site = {
        "annee_construction": 1978,
        "local_professionnel": False,
        "etage_sans_ascenseur": False,
    }
    site |= {"hyper_centre_abf": False}
    item = {"description": "baie", "type": "baie", "depose_integrale": False}
    known = _quote(client, fake_llm, chantier=site, items=[item | {"quantity": 1}])
    assert known["totals"]["complete"] is True
    for quantity in (None, 0, 1e30):
        quote = _quote(
            client, fake_llm, chantier=site, items=[item | {"quantity": quantity}]
        )
        assert (
            quote["totals"]["complete"] is False
            and quote["totals"]["amount_ttc"] is None
        )


def test_solar_factor_must_be_between_0_and_1(client, fake_llm):
    for sw, status in ((0.32, 200), (32, 422), (-1, 422)):
        reply = client.post(
            "/api/pre-devis/recalcul", json={"extraction": {}, "sw": {"DEMO": sw}}
        )
        assert reply.status_code == status
    rule = {"code": "R", "priorite": 1, "taux_tva_pct": 5.5, "logique_conditions": "ET"}
    rule |= {"seuil": 1.3, "operateur": "<=", "seuil_sw": 0.3, "operateur_sw": ">="}
    rules = [{"regle": rule, "conditions": [], "source": None}]
    for sw, status in ((0.32, "determine"), (32, "inconnu")):
        result = regles.evaluer_tva(
            {"ref": "P"}, "X", rules, {"R": {"statut": "indetermine"}}, {}, sw
        )
        assert result["statut"] == status


def test_incomplete_llm_answer_is_still_read(client, fake_llm):
    items = [{"description": None, "room": 1, "type": "baie"}]
    quote = _quote(
        client, fake_llm, client=None, chantier=None, items=items, to_clarify=None
    )
    assert quote["client"]["missing"] and len(quote["lines"]) == 1
    assert _quote(client, fake_llm, items=None)["lines"] == []


def test_malformed_tool_call_does_not_crash():
    call = {"id": "1", "function": {"name": "taux_tva", "arguments": "null"}}
    reply = llm.parse_reply(
        llm.Provider("x", "", ""), {"choices": [{"message": {"tool_calls": [call]}}]}
    )
    assert reply.tool_calls[0].arguments == {}
    graph = SimpleNamespace(taux_tva=lambda ref, chantier: chantier.items())
    assert "erreur" in executer(graph, "taux_tva", {"ref": "P", "chantier": "maison"})


def test_agencement_answer_reaches_the_vat_rules():
    """Bruno répond « non » sur un ticket : la règle ne doit plus supposer un agencement pur."""
    chantier = Chantier.model_validate({"agencement_mobilier_pur": "non"})
    contexte, _ = contexte_de(chantier, date(2026, 12, 17))
    assert regles.contexte_chantier(contexte, regles.AGENCEMENT)["agencement_mobilier_pur"] is False


def test_ligatures_are_folded():
    assert fold("Œil-de-Bœuf") == fold("oeil de boeuf".replace(" ", "-")) == "oeil-de-boeuf"
