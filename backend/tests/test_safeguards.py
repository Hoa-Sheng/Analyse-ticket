"""Protections autour de l'envoi : chacune doit faire échouer un test si on l'enlève."""

import sqlite3
from pathlib import Path

import pytest
from app.services.text import amounts_in


def _email(client, email_id: int) -> dict:
    return client.get(f"/api/emails/{email_id}").json()


def _edit(client, email_id: int, **changes) -> dict:
    reply = client.patch(
        f"/api/emails/{email_id}",
        json={"version": _email(client, email_id)["version"]} | changes,
    )
    assert reply.status_code == 200, reply.text
    return reply.json()


def _ticket(client, ticket_id: int) -> dict:
    return client.get(f"/api/tickets/{ticket_id}").json()


def _patch_ticket(client, ticket_id: int, **changes):
    return client.patch(
        f"/api/tickets/{ticket_id}",
        json={"version": _ticket(client, ticket_id)["version"]} | changes,
    )


def _send(client, email: dict):
    return client.post(
        f"/api/emails/{email['id']}/send",
        json={
            "version": email["version"],
            "recipient": email["recipient"],
            "amount_ht": email["amount_ht"]["value"],
        },
    )


def _validate(client, email: dict):
    return client.post(
        f"/api/emails/{email['id']}/validate", json={"version": email["version"]}
    )


def _create(client, ticket_id: int, kind: str) -> dict:
    return client.post(
        "/api/emails", json={"ticket_id": ticket_id, "kind": kind}
    ).json()


def _blocking(email: dict) -> list[str]:
    return [a["code"] for a in email["alerts"] if a["level"] == "bloquant"]


def _sql(db_path: Path, query: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute(query)
    conn.commit()
    conn.close()


def test_content_changed_outside_the_app_is_never_sent(client, db_path, mails):
    """L'empreinte seule détecte ce cas : ni la version ni le montant n'ont bougé."""
    email = _email(client, 12)
    _sql(db_path, "UPDATE emails SET body = body || ' !' WHERE id = 12")
    assert _send(client, email).json()["detail"]["code"] == "email_non_valide"
    assert mails == []


@pytest.mark.parametrize(
    "query",
    [
        "UPDATE tickets SET amount_ht = 1 WHERE id = 12",
        "UPDATE applied_rules SET rate_pct = 20 WHERE ticket_id = 12",
    ],
)
def test_ticket_changed_outside_the_app_blocks_sending(client, db_path, mails, query):
    email = _email(client, 12)
    _sql(db_path, query)
    assert _send(client, email).json()["detail"]["code"] == "email_non_valide"
    assert mails == []


def test_email_cannot_change_while_it_is_being_sent(client, db_path):
    email = _email(client, 12)
    _sql(db_path, "UPDATE emails SET sending = 1 WHERE id = 12")
    reply = client.patch(
        "/api/emails/12", json={"version": email["version"], "subject": "Autre"}
    )
    assert reply.json()["detail"]["code"] == "envoi_en_cours"
    _patch_ticket(client, 12, amount_ht=99)
    assert _email(client, 12)["amount_ht"] == email["amount_ht"]


def test_send_date_is_recorded(client, mails):
    _send(client, _email(client, 12))
    email = _email(client, 12)
    assert email["sent_at"] and email["simulated"] is True


@pytest.mark.parametrize(
    "recipient",
    [
        "a@example.com,",
        "a,b@example.com",
        "a@example.com, b@example.com",
        "Bruno<a@example.com>",
        "a@example",
        "a b@example.com",
    ],
)
def test_only_one_plain_address_is_accepted(client, recipient):
    email = _edit(client, 11, recipient=recipient)
    assert "destinataire_invalide" in _blocking(email)
    assert _validate(client, email).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"subject": "Devis\r\nBcc: a@example.com"},
        {"subject": "   "},
        {"body": " \n "},
        {"body": "a" * 20001},
    ],
)
def test_unsafe_or_empty_text_is_refused(client, change):
    version = _email(client, 11)["version"]
    reply = client.patch("/api/emails/11", json={"version": version} | change)
    assert reply.status_code == 422


@pytest.mark.parametrize("amount", [0, -5, 0.001, 1e308, True, "12"])
def test_absurd_amounts_are_refused(client, amount):
    assert _patch_ticket(client, 7, amount_ht=amount).status_code == 422


def test_null_amount_does_not_erase_the_known_one(client):
    _patch_ticket(client, 7, amount_ht=None)
    assert _ticket(client, 7)["amount_ht"]["value"] == 4120


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Montant HT : 2 150,00 €", [2150.0]),
        ("2\u202f150,00\u00a0€", [2150.0]),
        ("2.150 € puis 150,5 euros", [2150.0, 150.5]),
        ("DM-2026-111 : 300 €", [300.0]),
        ("devis 12\n1 500 €", [1500.0]),
        ("aucun prix", []),
    ],
)
def test_amounts_are_read_whole(text, expected):
    assert amounts_in(text) == expected


def test_wrong_price_in_the_text_blocks_a_quote(client):
    body = _email(client, 11)["body"]
    assert _blocking(_edit(client, 11, body=body.replace("2 150,00", "150,00"))) == [
        "montant_different"
    ]
    assert "montant_different" in _blocking(_edit(client, 11, body="Voici le devis."))
    assert _blocking(_edit(client, 11, body=body)) == []


def test_wrong_rate_in_the_text_blocks_a_quote(client):
    body = _email(client, 11)["body"]
    assert _blocking(_edit(client, 11, body=body.replace("5,5 %", "10 %"))) == [
        "tva_differente"
    ]


def test_wrong_price_in_the_text_blocks_a_reminder(client):
    email = _create(client, 14, "relance")
    wrong = _edit(client, email["id"], body=email["body"].replace("2 150", "300"))
    assert _blocking(wrong) == ["montant_different"]
    # Une relance peut ne rappeler aucun prix.
    assert _blocking(_edit(client, email["id"], body="Avez-vous pu regarder ?")) == []


def test_untouched_draft_follows_the_ticket_amount(client):
    _patch_ticket(client, 11, amount_ht=3000)
    email = _email(client, 11)
    assert "3 000,00 €" in email["body"] and _blocking(email) == []


def test_edited_draft_keeps_its_text_and_is_blocked(client):
    edited = _email(client, 11)["body"] + "\nBonne journée."
    _edit(client, 11, body=edited)
    _patch_ticket(client, 11, amount_ht=3000)
    email = _email(client, 11)
    assert email["body"] == edited
    assert _blocking(email) == ["montant_different"]


@pytest.mark.parametrize(
    ("ticket_id", "step"), [(12, "refuse"), (12, "en_cours"), (16, "accepte")]
)
def test_pending_email_is_cancelled_when_the_quote_moves_on(
    client, mails, ticket_id, step
):
    email = _email(client, ticket_id)
    assert _patch_ticket(client, ticket_id, step=step).status_code == 200
    assert _email(client, ticket_id)["status"] == "annule"
    assert _send(client, email).status_code == 409
    assert mails == []
    todo = client.get("/api/dashboard").json()["todo"]
    assert ticket_id not in [t["ticket_id"] for t in todo if t["email_id"]]


def test_step_is_checked_again_when_sending(client, db_path, mails):
    email = _email(client, 12)
    _sql(db_path, "UPDATE tickets SET step = 'refuse' WHERE id = 12")
    assert _send(client, email).json()["detail"]["code"] == "etape_interdite"
    assert mails == []


def test_step_is_checked_when_validating(client, db_path):
    email = _email(client, 11)
    _sql(db_path, "UPDATE tickets SET step = 'refuse' WHERE id = 11")
    assert _validate(client, email).json()["detail"]["code"] == "etape_interdite"


def test_answered_question_cancels_the_request_and_resumes_the_quote(client):
    assert _ticket(client, 9)["next_action"]["kind"] == "demander_info"
    ticket = _patch_ticket(client, 9, chantier={"age_logement_ans": 25}).json()
    assert ticket["next_action"]["kind"] == "reprendre"
    assert _email(client, 9)["status"] == "annule"


def test_missing_amount_is_asked_to_bruno_then_the_quote_resumes(client):
    assert _ticket(client, 10)["next_action"]["kind"] == "completer"
    ticket = _patch_ticket(client, 10, amount_ht=1548.72).json()
    assert ticket["next_action"]["kind"] == "reprendre"
    assert ticket["missing_info"] == []


def test_information_request_waits_for_the_client_whatever_the_step(client):
    _patch_ticket(client, 5, chantier={"age_logement_ans": None})
    assert 5 in [t["ticket_id"] for t in client.get("/api/dashboard").json()["todo"]]
    email = _create(client, 5, "demande_info")
    _send(client, _validate(client, email).json())
    assert _ticket(client, 5)["next_action"]["kind"] == "attendre"
    assert 5 not in [
        t["ticket_id"] for t in client.get("/api/dashboard").json()["todo"]
    ]
    _patch_ticket(client, 5, chantier={"age_logement_ans": 25})
    assert _ticket(client, 5)["next_action"]["kind"] != "attendre"


@pytest.mark.parametrize("q", ["helene", "HÉLÈNE", "hélène", "rossignol"])
def test_search_ignores_accents_and_case(client, q):
    items = client.get("/api/tickets", params={"q": q}).json()["items"]
    assert items and all(i["client"]["name"] == "Hélène Rossignol" for i in items)


@pytest.mark.parametrize(
    "field", ["depose_integrale", "etage_sans_ascenseur", "hyper_centre_abf"]
)
def test_answers_about_the_fitting_keep_the_vat_rate(client, field):
    ticket = _patch_ticket(client, 11, chantier={field: True}).json()
    assert ticket["chantier"][field]["value"] is True
    assert ticket["tva_pct"]["value"] == 5.5
