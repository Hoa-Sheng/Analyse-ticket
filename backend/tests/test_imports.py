"""Imports par glisser-déposer, avec le faux graphe et le faux LLM du pré-devis, et un faux OCR."""

import base64
import json
import sqlite3

import pytest
from app.api.deps import get_graphe, get_llm, graphe_si_besoin
from app.services import imports

from tests.test_pre_devis_api import FakeGraph, FakeLlm

NOTE = "Famille Delmas, maison de 1978. Baie 240 alu au salon + 3 VR élec. Couleur volets ?"

# Texte inventé, au format des factures du pack (comme ingestion/test_import_sources.py).
TABLE_TEXT = """KPRO Menuiseries FACTURE N° FA1
Zi des Landes, 49 (fictif) Date : 01/02/2026
Client : ATELIERS MICHEL (fictif) - Angers
Réf. Désignation Qté PU HT
PF-PVC Porte-fenétre PVC 2 100,00
VB-BOIS Volet battant bois 3 50,00
Total HT : 350,00 €
TVA 20 % : 70,00 €
TTC : 420,00 €
"""
SPARSE_TEXT = """KPRO Menuiseries
FACTURE N° FA1
Zi des Landes, 49 (fictif)
Date : 01/02/2026
Client : ATELIERS MICHEL (fictif) - Angers
PF-PVC
Porte-fenétre PVC
VB-BOIS
Volet battant bois
Total HT : 350,00 €
TVA 20 % : 70,00 €
TTC : 420,00 €
"""
JPEG = b"\xff\xd8\xff\xe0" + b"image de test"


@pytest.fixture
def fake_llm(client):
    fake = FakeLlm()
    client.app.dependency_overrides[get_llm] = lambda: fake
    client.app.dependency_overrides[get_graphe] = FakeGraph
    yield fake
    client.app.dependency_overrides.clear()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


@pytest.fixture
def fake_ocr(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    calls: list[int] = []

    def run_ocr(image: bytes, mode: int) -> str:
        calls.append(mode)
        return TABLE_TEXT if mode == 6 else SPARSE_TEXT

    monkeypatch.setattr(imports._ingestion(), "run_ocr", run_ocr)
    return calls


def test_note_becomes_a_ticket_with_its_questions_and_is_kept(client, fake_llm, db_path):
    response = client.post("/api/imports/notes", json={"filename": "note_99.txt", "text": NOTE})
    assert response.status_code == 201
    created = response.json()
    assert created["reference"].startswith("NC-2026-")
    assert (created["client"], created["lines"], created["lines_priced"]) == ("Famille Delmas", 2, 0)

    ticket = client.get(f"/api/tickets/{created['ticket_id']}").json()
    assert created["step"] == ticket["step"] == "info_manquante"
    assert ticket["date"]["value"] == "2026-12-17"   # date de l'application, pas celle du graphe
    assert [line["product_ref"] for line in ticket["lines"]] == ["DEMO-BAIE-240", "DEMO-VR-ELEC"]
    # Ce que la note ne dit pas reste à demander, rien n'est deviné.
    assert "local_professionnel" in {m["information"] for m in ticket["missing_info"]}
    assert ticket["chantier"]["etage_sans_ascenseur"]["value"] is None
    assert ticket["chantier"]["age_logement_ans"]["value"] == 48

    conn = sqlite3.connect(db_path)
    row = conn.execute("SELECT filename, text FROM site_notes WHERE ticket_id = ?", (created["ticket_id"],)).fetchone()
    history = [r[0] for r in conn.execute("SELECT text FROM ticket_history WHERE ticket_id = ?",
                                          (created["ticket_id"],))]
    conn.close()
    assert row == ("note_99.txt", NOTE)
    assert "À clarifier : Couleur des volets non précisée" in history


def test_note_ticket_vat_is_computed_once_bruno_answers(client, fake_llm):
    client.app.dependency_overrides[graphe_si_besoin] = lambda: FakeGraph
    created = client.post("/api/imports/notes", json={"filename": "n.txt", "text": NOTE}).json()
    url = f"/api/tickets/{created['ticket_id']}"
    ticket = client.get(url).json()
    assert ticket["tva"]["rate_pct"]["value"] is None   # local professionnel inconnu : rien n'est deviné
    reply = client.patch(url, json={"version": ticket["version"], "chantier": {"local_professionnel": False}})
    tva = reply.json()["tva"]
    # Maison de 1978, habitation : DEMO-TVA-10 pour la baie comme pour les volets.
    assert (tva["rate_pct"]["value"], tva["rule_code"], tva["origin"]) == (10, "DEMO-TVA-10", "calcul")
    assert tva["mention"] == "Attestation de TVA à taux réduit à fournir."


def test_complete_note_applies_pre_devis_tva_to_ticket(client, fake_llm, db_path):
    fake_llm.content = json.dumps({
        "client": "Famille Complete",
        "chantier": {
            "annee_construction": 1978,
            "local_professionnel": False,
            "etage_sans_ascenseur": False,
        },
        "items": [{
            "description": "Baie 240 alu",
            "room": "Salon",
            "type": "baie",
            "material": "alu",
            "quantity": 1,
            "width_cm": 240,
            "depose_integrale": False,
        }],
        "to_clarify": [],
        "off_quote": [],
    })

    response = client.post(
        "/api/imports/notes",
        json={"filename": "note_complete.txt", "text": "Famille Complete, maison de 1978, baie 240 alu."},
    )
    assert response.status_code == 201
    ticket_id = response.json()["ticket_id"]

    ticket = client.get(f"/api/tickets/{ticket_id}").json()
    assert ticket["tva"]["rate_pct"]["value"] == 10
    assert ticket["tva"]["rule_code"] == "DEMO-TVA-10"

    conn = sqlite3.connect(db_path)
    applied = conn.execute(
        "SELECT rule_code, rate_pct FROM applied_rules WHERE ticket_id = ?",
        (ticket_id,),
    ).fetchone()
    conn.close()
    assert applied == ("DEMO-TVA-10", 10)


def test_same_note_twice_creates_one_ticket(client, fake_llm):
    first = client.post("/api/imports/notes", json={"filename": "a.txt", "text": NOTE}).json()
    again = client.post("/api/imports/notes", json={"filename": "b.txt", "text": NOTE + "\n"})
    assert again.status_code == 409
    assert again.json()["detail"]["ticket_id"] == first["ticket_id"]


def test_unreadable_note_creates_nothing(client, fake_llm, db_path):
    fake_llm.content = "pas du JSON"
    response = client.post("/api/imports/notes", json={"filename": "a.txt", "text": NOTE})
    assert response.status_code == 502
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT count(*) FROM site_notes").fetchone()[0] == 0
    conn.close()


def test_invoice_is_read_and_stored(client, fake_ocr):
    response = client.post("/api/imports/factures", json={"filename": "scan.jpg", "content_base64": _b64(JPEG)})
    assert response.status_code == 201
    invoice = response.json()
    assert (invoice["number"], invoice["supplier"], invoice["invoice_date"]) == ("FA1", "KPRO Menuiseries", "2026-02-01")
    assert (invoice["total_ht"], invoice["tva_pct"], invoice["total_ttc"]) == (350.0, 20.0, 420.0)
    assert [(li["product_ref"], li["quantity"], li["unit_price_ht"]) for li in invoice["lines"]] == [
        ("PF-PVC", 2, 100.0), ("VB-BOIS", 3, 50.0)]
    assert invoice["to_check"] == []
    assert client.get("/api/imports/factures").json()[0]["id"] == invoice["id"]


def test_same_invoice_twice_is_refused(client, fake_ocr):
    body = {"filename": "scan.jpg", "content_base64": _b64(JPEG)}
    first = client.post("/api/imports/factures", json=body).json()
    again = client.post("/api/imports/factures", json=body)
    assert again.status_code == 409
    assert again.json()["detail"]["invoice_id"] == first["id"]


def test_invoice_must_be_an_image(client, fake_ocr):
    response = client.post("/api/imports/factures",
                           json={"filename": "x.pdf", "content_base64": _b64(b"%PDF-1.4")})
    assert response.status_code == 415
    assert fake_ocr == []


def test_missing_tesseract_is_a_clear_503(client, monkeypatch):
    def no_ocr(image: bytes, mode: int) -> str:
        raise SystemExit("Tesseract est introuvable")

    monkeypatch.setattr(imports._ingestion(), "run_ocr", no_ocr)
    response = client.post("/api/imports/factures", json={"filename": "s.jpg", "content_base64": _b64(JPEG)})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "ocr_indisponible"
    assert json.loads(json.dumps(client.get("/api/imports/factures").json())) == []
