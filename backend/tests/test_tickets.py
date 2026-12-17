from urllib.parse import urlencode

import pytest


def code(r) -> str:
    return r.json()["detail"]["code"]


def patch(client, ticket_id: int, **fields):
    version = client.get(f"/api/tickets/{ticket_id}").json()["version"]
    return client.patch(
        f"/api/tickets/{ticket_id}", json={"version": version, **fields}
    )


def query(flt: dict) -> str:
    pairs = []
    for k, v in flt.items():
        pairs += [(k, x) for x in v] if isinstance(v, list) else [(k, v)]
    return urlencode(pairs)


def test_meta(client):
    assert client.get("/api/meta").json() == {
        "data_mode": "demo",
        "email_mode": "simulation",
        "today": "2026-12-17",
    }


def test_forbidden_step_changes(client):
    assert (
        code(patch(client, 4, step="a_valider")) == "etape_interdite"
    )  # a_faire -> a_valider
    assert (
        code(patch(client, 19, step="refuse")) == "etape_interdite"
    )  # accepte -> refuse
    assert (
        code(patch(client, 14, step="a_faire")) == "etape_interdite"
    )  # envoye -> a_faire
    assert patch(client, 4, step="a_valider").status_code == 409


def test_envoye_cannot_be_set_from_a_valider(client):
    r = patch(client, 11, step="envoye")
    assert r.status_code == 409 and code(r) == "etape_interdite"
    assert "envoye" not in client.get("/api/tickets/11").json()["allowed_steps"]
    assert client.get("/api/tickets/11").json()["step"] == "a_valider"


def test_allowed_step_changes_and_history(client):
    r = patch(client, 4, step="en_cours", note="Vu avec le client")
    assert r.status_code == 200 and r.json()["step"] == "en_cours"
    texts = [h["text"] for h in r.json()["history"]]
    assert "Vu avec le client" in texts and any("Étape" in t for t in texts)
    assert r.json()["version"] == 2


def test_clarify_to_envoye_sends_no_email(client, mails):
    r = patch(client, 1, step="envoye")
    assert r.status_code == 200 and r.json()["step"] == "envoye"
    assert any("Aucun email n'a été envoyé" in h["text"] for h in r.json()["history"])
    assert mails == [] and r.json()["emails"] == []


def test_stale_ticket_version_and_unknown_ticket(client):
    r = client.patch("/api/tickets/4", json={"version": 42, "step": "en_cours"})
    assert r.status_code == 409 and code(r) == "version_perimee"
    assert client.get("/api/tickets/4").json()["step"] == "a_faire"
    assert client.get("/api/tickets/999").status_code == 404
    assert (
        client.patch(
            "/api/tickets/4", json={"version": 1, "step": "nimporte"}
        ).status_code
        == 422
    )


def test_chantier_change_invalidates_applied_tva_and_validated_emails(client):
    before = client.get("/api/tickets/12").json()
    assert (
        before["tva_pct"]["value"] == 5.5
        and before["tva"]["rule_code"] == "RGE-BAIE-02"
    )
    assert client.get("/api/emails/12").json()["status"] == "valide"
    r = patch(client, 12, chantier={"age_logement_ans": 1})
    assert r.status_code == 200
    t = r.json()
    assert (
        t["tva_pct"]["value"] is None
        and "à recalculer" in t["tva_pct"]["missing"]["reason"].lower()
    )
    assert t["tva"]["rule_code"] is None and t["tva"]["origin"] == "fichier"
    assert t["chantier"]["age_logement_ans"]["value"] == 1
    e = client.get("/api/emails/12").json()
    assert e["status"] == "brouillon" and e["tva_pct"]["value"] is None
    assert "tva_inconnue" in [a["code"] for a in e["alerts"]]


def test_unchanged_value_keeps_everything(client):
    t = client.get("/api/tickets/12").json()
    r = patch(
        client,
        12,
        chantier={"age_logement_ans": t["chantier"]["age_logement_ans"]["value"]},
    )
    assert r.json()["version"] == t["version"] and r.json()["tva_pct"]["value"] == 5.5


def test_unknown_values_are_null_never_zero(client):
    t = client.get("/api/tickets/9").json()
    assert t["chantier"]["age_logement_ans"]["value"] is None
    assert (
        t["chantier"]["age_logement_ans"]["missing"]["information"]
        == "age_logement_ans"
    )
    assert t["tva_pct"]["value"] is None and t["tva_pct"]["raw"] == "?"
    assert t["missing_info"][0]["information"] == "age_logement_ans"
    assert client.get("/api/tickets/10").json()["amount_ht"] == {
        "value": None,
        "raw": "12?0",
        "missing": client.get("/api/tickets/10").json()["amount_ht"]["missing"],
    }
    d17 = client.get("/api/tickets/17").json()
    assert (
        d17["date"]["value"] is None
        and d17["date"]["raw"] == "05/12"
        and d17["overdue_days"] is None
    )


def test_detail_shape(client):
    t = client.get("/api/tickets/4").json()
    assert t["tva"] == {
        "rate_pct": {"value": 5.5, "raw": "5,5 %", "missing": None},
        "rule_code": "RGE-PORTE-03",
        "mention": "Attestation de TVA à taux réduit à fournir.",
        "sources": ["CGI Art. 278-0 bis A"],
        "origin": "fichier",
    }
    assert (
        t["lines"][0]["product_ref"] == "KL-PORTE-ALU-03"
        and t["lines"][0]["mapping_status"] == "valide"
    )
    assert t["allowed_steps"] == ["en_cours", "info_manquante", "refuse"]


def test_filters(client):
    def ids(qs: str) -> list[int]:
        return sorted(
            i["id"]
            for i in client.get(f"/api/tickets?{qs}&page_size=100").json()["items"]
        )

    assert client.get("/api/tickets").json()["total"] == 24
    assert ids("step=a_faire&step=en_cours") == [4, 5, 6, 7, 8, 22, 23]
    assert ids("overdue=true") == [14, 15, 16, 18]
    assert ids("issue=doublon") == [18]
    assert ids("issue=statut") == [1, 2, 3]
    assert ids("client=castaing") == [7, 15]
    assert ids("q=bordeaux") == [1, 11]
    assert ids("q=DM-2026-104") == [4]
    assert ids("q=%25") == []  # le joker n'est pas interprété
    assert client.get("/api/tickets?issue=nimporte").status_code == 422
    assert client.get("/api/tickets?step=nimporte").status_code == 422


def test_sort_and_pagination(client):
    urgent = client.get("/api/tickets").json()["items"]
    assert [i["id"] for i in urgent[:4]] == [
        14,
        18,
        16,
        15,
    ]  # relances en retard, la plus ancienne d'abord
    assert (
        urgent[0]["overdue_days"] == 27
        and urgent[0]["next_action"]["kind"] == "relancer"
    )
    by_date = [
        i["date"]["value"]
        for i in client.get("/api/tickets?sort=date&page_size=100").json()["items"]
    ]
    known = [d for d in by_date if d]
    assert known == sorted(known, reverse=True) and by_date[-1] is None
    seen: list[int] = []
    for page in (1, 2, 3):
        r = client.get(f"/api/tickets?page={page}&page_size=10").json()
        assert r["total"] == 24 and r["page"] == page and r["page_size"] == 10
        seen += [i["id"] for i in r["items"]]
    assert len(seen) == 24 and len(set(seen)) == 24
    assert client.get("/api/tickets?page=4&page_size=10").json()["items"] == []
    assert client.get("/api/tickets?page_size=101").status_code == 422
    assert client.get("/api/tickets?page=0").status_code == 422


def test_dashboard_matches_filtered_lists(client):
    d = client.get("/api/dashboard").json()
    figures = {f["key"]: f for f in d["figures"]}
    assert set(figures) == {
        "devis_a_faire",
        "devis_en_cours",
        "envoyes_sans_reponse",
        "montant_en_attente",
    }
    for f in d["figures"]:
        listed = client.get(f"/api/tickets?{query(f['filter'])}&page_size=100").json()
        if f["unit"] == "devis":
            assert f["value"]["value"] == listed["total"]
        else:
            amounts = [
                i["amount_ht"]["value"]
                for i in listed["items"]
                if i["amount_ht"]["value"] is not None
            ]
            assert f["value"]["value"] == pytest.approx(sum(amounts))
            assert f["note"] and "Doublons possibles" in f["note"]
    assert figures["devis_a_faire"]["value"]["value"] == 3
    assert figures["montant_en_attente"]["value"]["value"] == pytest.approx(
        1420 + 2150 + 1980 + 2380 + 1425 + 2150
    )
    issues = {i["kind"]: i for i in d["data_issues"]}
    assert set(issues) == {"doublon", "date", "montant", "tva", "statut"}
    for i in d["data_issues"]:
        assert (
            i["count"]
            == client.get(f"/api/tickets?{query(i['filter'])}").json()["total"]
        )
    assert (
        issues["doublon"]["count"] == 1
        and issues["montant"]["count"] == 1
        and issues["date"]["count"] == 1
    )


def test_dashboard_steps_cover_every_ticket(client):
    steps = client.get("/api/dashboard").json()["steps"]
    assert len(steps) == 8  # une étape vide reste affichée, à zéro
    for s in steps:
        listed = client.get(f"/api/tickets?{query(s['filter'])}").json()
        assert s["count"] == listed["total"]
    total = client.get("/api/tickets").json()["total"]
    assert sum(s["count"] for s in steps) == total


def test_amount_change_keeps_the_previous_amount(client):
    for ticket_id, old in ((11, "2 150,00 €"), (10, "inconnu")):
        r = patch(client, ticket_id, amount_ht=2500)
        assert r.status_code == 200
        texts = [h["text"] for h in r.json()["history"]]
        assert f"Montant HT du devis : {old} puis 2 500,00 €." in texts


def test_dashboard_todo_and_jobs(client):
    d = client.get("/api/dashboard").json()
    kinds = [t["kind"] for t in d["todo"]]
    assert kinds == sorted(
        kinds,
        key=[
            "email_a_valider",
            "relance_en_retard",
            "info_manquante",
            "devis_a_faire",
        ].index,
    )
    relances = [t for t in d["todo"] if t["kind"] == "relance_en_retard"]
    # Les tickets 15 et 16 sont en retard aussi, mais leur relance attend déjà
    # d'être relue (15) ou a échoué (16) : c'est l'email qu'il faut ouvrir.
    assert [t["ticket_id"] for t in relances] == [14, 18]
    assert relances[0]["since_days"] == 27
    emails = [t["ticket_id"] for t in d["todo"] if t["kind"] == "email_a_valider"]
    assert {15, 16} <= set(emails)
    assert all(t["email_id"] for t in d["todo"] if t["kind"] == "email_a_valider")
    jobs = d["upcoming_jobs"]
    assert jobs["empty_reason"] is None and len(jobs["items"]) == 6
    assert all("2026-12-17" <= j["day"] <= "2026-12-30" for j in jobs["items"])


def test_dashboard_without_upcoming_jobs(client, monkeypatch):
    monkeypatch.setenv("DEMO_TODAY", "2027-06-01")
    jobs = client.get("/api/dashboard").json()["upcoming_jobs"]
    assert jobs["items"] == [] and "Aucune pose" in jobs["empty_reason"]
