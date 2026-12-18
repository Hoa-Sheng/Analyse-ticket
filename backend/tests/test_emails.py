import logging
import threading
import time

import pytest
from app.main import create_app
from fastapi.testclient import TestClient

from tests.conftest import login


def code(r) -> str:
    return r.json()["detail"]["code"]


def ver(client: TestClient, email_id: int) -> int:
    return client.get(f"/api/emails/{email_id}").json()["version"]


def send_payload(client: TestClient, email_id: int) -> dict:
    e = client.get(f"/api/emails/{email_id}").json()
    return {
        "version": e["version"],
        "recipient": e["recipient"],
        "amount_ht": e["amount_ht"]["value"],
    }


def test_send_without_validation_is_refused(client, mails):
    r = client.post("/api/emails/11/send", json=send_payload(client, 11))
    assert r.status_code == 409 and code(r) == "email_non_valide"
    assert mails == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("recipient", "autre@example.com"),
        ("subject", "Autre objet"),
        ("body", "Autre texte"),
    ],
)
def test_editing_a_validated_email_cancels_validation(client, mails, field, value):
    r = client.patch("/api/emails/12", json={"version": ver(client, 12), field: value})
    assert r.status_code == 200
    assert (
        r.json()["status"] == "brouillon" and r.json()["validation_cancelled"] is True
    )
    assert r.json()["validated_at"] is None
    r = client.post("/api/emails/12/send", json=send_payload(client, 12))
    assert r.status_code == 409 and code(r) == "email_non_valide"
    assert mails == []


def test_changing_ticket_amount_cancels_validation(client, mails):
    t = client.get("/api/tickets/12").json()
    r = client.patch(
        "/api/tickets/12", json={"version": t["version"], "amount_ht": 2500}
    )
    assert r.status_code == 200 and r.json()["amount_ht"]["value"] == 2500
    e = client.get("/api/emails/12").json()
    assert e["status"] == "brouillon" and e["amount_ht"]["value"] == 2500
    r = client.post("/api/emails/12/send", json=send_payload(client, 12))
    assert r.status_code == 409 and mails == []


def test_stale_version_is_refused(client, mails):
    assert (
        client.patch("/api/emails/11", json={"version": 99, "subject": "x"}).status_code
        == 409
    )
    r = client.post("/api/emails/11/validate", json={"version": 99})
    assert r.status_code == 409 and code(r) == "version_perimee"
    payload = send_payload(client, 12) | {"version": 99}
    r = client.post("/api/emails/12/send", json=payload)
    assert r.status_code == 409 and code(r) == "version_perimee" and mails == []


@pytest.mark.parametrize(
    "change", [{"recipient": "autre@example.com"}, {"amount_ht": 1.0}]
)
def test_different_confirmation_is_refused(client, mails, change):
    r = client.post("/api/emails/12/send", json=send_payload(client, 12) | change)
    assert r.status_code == 409 and code(r) == "confirmation_differente"
    assert mails == []


def test_sequential_double_send_sends_once(client, mails):
    payload = send_payload(client, 12)
    first = client.post("/api/emails/12/send", json=payload)
    assert first.status_code == 200
    body = first.json()
    assert (
        body["status"] == "envoye"
        and body["already_sent"] is False
        and body["simulated"] is True
    )
    second = client.post("/api/emails/12/send", json=payload)
    assert second.status_code == 200 and second.json()["already_sent"] is True
    assert len(mails) == 1
    assert client.get("/api/tickets/12").json()["step"] == "envoye"


def test_concurrent_send_sends_once(db_path, monkeypatch):
    sent: list[int] = []

    def slow_deliver(email_id: int) -> None:
        time.sleep(0.3)  # élargit la fenêtre où deux requêtes se croisent
        sent.append(email_id)

    monkeypatch.setattr("app.services.mailer.deliver", slow_deliver)
    with TestClient(create_app()) as c:
        payload = send_payload(login(c), 12)
    results = []
    barrier = threading.Barrier(6)

    def worker() -> None:
        with TestClient(create_app()) as own:
            login(own)
            barrier.wait()
            results.append(own.post("/api/emails/12/send", json=payload))

    threads = [threading.Thread(target=worker) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(sent) == 1
    fresh = [
        r for r in results if r.status_code == 200 and r.json()["already_sent"] is False
    ]
    assert len(fresh) == 1
    for r in results:
        assert r.status_code == 200 or code(r) == "envoi_en_cours"


def test_failed_delivery_goes_to_echec_and_is_not_retried(client, monkeypatch):
    def boom(_: int) -> None:
        raise RuntimeError("panne")

    monkeypatch.setattr("app.services.mailer.deliver", boom)
    r = client.post("/api/emails/12/send", json=send_payload(client, 12))
    assert r.status_code == 200 and r.json()["status"] == "echec" and r.json()["error"]
    r = client.post("/api/emails/12/send", json=send_payload(client, 12))
    assert r.status_code == 409 and code(r) == "email_non_valide"


def test_blocking_alert_missing_recipient(client):
    e = client.get("/api/emails/15").json()
    assert e["recipient"] is None
    assert {"level": "bloquant", "code": "destinataire_absent"}.items() <= e["alerts"][
        0
    ].items()
    r = client.post("/api/emails/15/validate", json={"version": e["version"]})
    assert r.status_code == 409 and code(r) == "alerte_bloquante"


def test_blocking_alert_unknown_amount(client):
    t = client.get("/api/tickets/10").json()
    client.patch("/api/tickets/10", json={"version": t["version"], "step": "en_cours"})
    e = client.post("/api/emails", json={"ticket_id": 10, "kind": "envoi_devis"}).json()
    assert e["amount_ht"]["value"] is None
    assert "montant_inconnu" in [a["code"] for a in e["alerts"]]
    assert "0,00" not in e["body"] and "à confirmer" in e["body"]
    r = client.post(f"/api/emails/{e['id']}/validate", json={"version": e["version"]})
    assert r.status_code == 409 and code(r) == "alerte_bloquante"


def test_blocking_alert_unknown_tva(client):
    r = client.post("/api/emails", json={"ticket_id": 6, "kind": "envoi_devis"})
    assert r.status_code == 201
    e = r.json()
    assert e["tva_pct"]["value"] is None
    assert "tva_inconnue" in [a["code"] for a in e["alerts"]]
    assert "0 %" not in e["body"]
    assert client.get("/api/tickets/6").json()["step"] == "a_valider"
    r = client.post(f"/api/emails/{e['id']}/validate", json={"version": e["version"]})
    assert r.status_code == 409 and code(r) == "alerte_bloquante"


def test_create_quote_email_text_and_validation_flow(client, mails):
    e = client.post("/api/emails", json={"ticket_id": 7, "kind": "envoi_devis"}).json()
    assert (
        "4 120,00 €" in e["body"]
        and "20 %" in e["body"]
        and "Ateliers Michel" in e["body"]
    )
    assert e["status"] == "brouillon" and e["recipient"] is None  # client sans adresse
    r = client.patch(
        f"/api/emails/{e['id']}",
        json={"version": e["version"], "recipient": "caisse@example.com"},
    )
    assert r.json()["validation_cancelled"] is False
    v = client.post(
        f"/api/emails/{e['id']}/validate", json={"version": r.json()["version"]}
    ).json()
    assert v["status"] == "valide" and v["validated_at"]
    s = client.post(
        f"/api/emails/{e['id']}/send", json=send_payload(client, e["id"])
    ).json()
    assert s["status"] == "envoye" and len(mails) == 1


def test_create_email_in_wrong_step_is_refused(client):
    r = client.post("/api/emails", json={"ticket_id": 4, "kind": "envoi_devis"})
    assert r.status_code == 409 and code(r) == "etape_interdite"
    assert (
        client.post("/api/emails", json={"ticket_id": 4, "kind": "relance"}).status_code
        == 409
    )
    assert (
        client.post(
            "/api/emails", json={"ticket_id": 999, "kind": "relance"}
        ).status_code
        == 404
    )


def test_info_request_lists_missing_questions(client):
    missing = client.get("/api/tickets/9").json()["missing_info"]
    age = next(m for m in missing if m["information"] == "age_logement_ans")
    # L'email de démo du ticket 9 est encore en attente : sans l'annuler, il serait renvoyé.
    client.post("/api/emails/9/cancel", json={"version": ver(client, 9)})
    e = client.post("/api/emails", json={"ticket_id": 9, "kind": "demande_info"}).json()
    assert e["id"] != 9 and age["question"] in e["body"]


def test_info_request_never_asks_the_client_for_product_data(client):
    # Le facteur solaire (Sw) se demande au fournisseur : Bruno complète lui-même le texte.
    e = client.post("/api/emails", json={"ticket_id": 6, "kind": "demande_info"}).json()
    assert "Sw" not in e["body"]
    assert "texte_a_completer" in [a["code"] for a in e["alerts"]]
    assert client.get("/api/tickets/6").json()["step"] == "en_cours"


def test_frozen_emails(client):
    for action, payload in (("cancel", {}), ("validate", {})):
        r = client.post(
            f"/api/emails/13/{action}", json={"version": ver(client, 13)} | payload
        )
        assert r.status_code == 409 and code(r) == "email_fige"
    r = client.patch(
        "/api/emails/13", json={"version": ver(client, 13), "subject": "x"}
    )
    assert r.status_code == 409 and code(r) == "email_fige"
    again = client.post("/api/emails/13/send", json=send_payload(client, 13))
    assert again.status_code == 200 and again.json()["already_sent"] is True


def test_failed_email_returns_to_draft_when_edited(client):
    e = client.get("/api/emails/16").json()
    assert e["status"] == "echec" and e["error"]
    r = client.patch(
        "/api/emails/16", json={"version": e["version"], "body": "Texte revu"}
    )
    assert r.json()["status"] == "brouillon" and r.json()["error"] is None


def test_cancel_then_nothing_else(client):
    r = client.post("/api/emails/11/cancel", json={"version": ver(client, 11)})
    assert r.status_code == 200 and r.json()["status"] == "annule"
    r = client.post("/api/emails/11/send", json=send_payload(client, 11))
    assert r.status_code == 409 and code(r) == "email_fige"


def test_list_filters(client):
    assert [e["id"] for e in client.get("/api/emails?status=valide").json()] == [12]
    assert [e["id"] for e in client.get("/api/emails?ticket_id=9").json()] == [9]
    assert client.get("/api/emails/999").status_code == 404


def test_no_email_address_in_logs(client, caplog):
    caplog.set_level(logging.DEBUG)
    client.post("/api/emails/12/send", json=send_payload(client, 12))
    client.patch(
        "/api/emails/11",
        json={"version": ver(client, 11), "recipient": "secret.nom@example.com"},
    )
    client.post("/api/emails", json={"ticket_id": 7, "kind": "envoi_devis"})
    assert "@" not in caplog.text and "example.com" not in caplog.text
