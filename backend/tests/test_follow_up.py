"""Ce que Bruno voit après avoir agi : pas de rappel inutile, pas de doublon, pas d'impasse."""

import sqlite3

from app.main import create_app
from fastapi.testclient import TestClient

from tests.conftest import login


def _todo_ids(client: TestClient) -> list[int]:
    return [t["ticket_id"] for t in client.get("/api/dashboard").json()["todo"]]


def _validate_and_send(client: TestClient, email: dict) -> dict:
    email = client.post(
        f"/api/emails/{email['id']}/validate", json={"version": email["version"]}
    ).json()
    reply = client.post(
        f"/api/emails/{email['id']}/send",
        json={
            "version": email["version"],
            "recipient": email["recipient"],
            "amount_ht": email["amount_ht"]["value"],
        },
    )
    assert reply.status_code == 200, reply.text
    return reply.json()


def _create(client: TestClient, ticket_id: int, kind: str) -> dict:
    reply = client.post("/api/emails", json={"ticket_id": ticket_id, "kind": kind})
    assert reply.status_code == 201, reply.text
    return reply.json()


def test_sent_follow_up_stops_the_reminder(client):
    assert client.get("/api/tickets/14").json()["overdue_days"] is not None
    _validate_and_send(client, _create(client, 14, "relance"))
    assert client.get("/api/tickets/14").json()["overdue_days"] is None
    assert 14 not in _todo_ids(client)


def test_double_click_creates_one_draft(client):
    first, second = (_create(client, 14, "relance") for _ in range(2))
    assert first["id"] == second["id"]


def test_each_ticket_appears_once_in_todo(client):
    ids = _todo_ids(client)
    assert len(ids) == len(set(ids))


def test_cancelled_quote_email_can_be_prepared_again(client):
    email = client.get("/api/emails/11").json()
    client.post("/api/emails/11/cancel", json={"version": email["version"]})
    assert _create(client, 11, "envoi_devis")["id"] != 11


def test_quote_without_email_stays_in_todo(client):
    email = client.get("/api/emails/11").json()
    client.post("/api/emails/11/cancel", json={"version": email["version"]})
    item = next(
        t for t in client.get("/api/dashboard").json()["todo"] if t["ticket_id"] == 11
    )
    assert item["email_id"] is None


def test_unfinished_quote_asks_questions_before_the_email(client):
    unknown_tva, ready = (client.get(f"/api/tickets/{i}").json() for i in (6, 7))
    assert unknown_tva["next_action"]["kind"] == "completer"
    assert ready["next_action"]["kind"] == "terminer_devis"


def test_client_is_never_asked_for_the_price(client):
    ticket = client.get("/api/tickets/10").json()
    assert any(m["information"] == "montant_ht" for m in ticket["missing_info"])
    email = _create(client, 10, "demande_info")
    assert "montant" not in email["body"].lower()


def test_placeholder_blocks_validation(client):
    email = client.get("/api/emails/11").json()
    email = client.patch(
        "/api/emails/11",
        json={"version": email["version"], "body": email["body"] + "\n[à compléter]"},
    ).json()
    reply = client.post("/api/emails/11/validate", json={"version": email["version"]})
    assert reply.json()["detail"]["code"] == "alerte_bloquante"


def test_failed_email_can_be_validated_again_as_is(client):
    email = client.get("/api/emails/16").json()
    assert email["status"] == "echec"
    assert _validate_and_send(client, email)["status"] == "envoye"


def test_interrupted_send_is_reported_and_not_sent_again(db_path, mails):
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE emails SET sending = 1 WHERE id = 12")
    conn.commit()
    conn.close()
    with TestClient(create_app()) as client:
        email = login(client).get("/api/emails/12").json()
    assert email["status"] == "echec"
    assert "interrompu" in email["error"]
    assert mails == []


def test_history_has_no_technical_names(client):
    version = client.get("/api/tickets/4").json()["version"]
    ticket = client.patch(
        "/api/tickets/4",
        json={"version": version, "chantier": {"age_logement_ans": 30}},
    ).json()
    email = client.get("/api/emails/11").json()
    client.patch(
        "/api/emails/11", json={"version": email["version"], "subject": "Autre objet"}
    )
    texts = [h["text"] for h in ticket["history"]]
    texts += [h["text"] for h in client.get("/api/tickets/11").json()["history"]]
    assert not [t for t in texts if "_" in t or "subject" in t]
