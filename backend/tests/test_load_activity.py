"""Chargement du suivi des devis et du planning (db/load_activity.py). Données inventées."""

import importlib.util
from pathlib import Path

import pytest
from app.db.connection import connect, init_db

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "load_activity", REPO / "db" / "load_activity.py"
)
load_activity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(load_activity)


def quote(reference: str, **fields: object) -> dict:
    base = {
        "N°": reference,
        "date": "2026-03-04",
        "client": "Mme Exemple",
        "ville": "Villeneuve",
        "objet": "Fenêtre alu, Volet roulant",
        "montant": 1000,
        "TVA?": None,
        "statut": None,
        "relance": None,
        "remarque": None,
        "_source": {"ligne": 3},
    }
    return base | fields


def job(**fields: object) -> dict:
    base = {
        "semaine": "S2",
        "jour": "mer",
        "équipe": "Equipe A",
        "client": "Mme Exemple",
        "adresse": "Villeneuve",
        "ouvrage": "Fenêtre alu",
        "heures prévues": 4,
    }
    return base | fields


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-11-28", "2026-11-28"),
        ("17/02/2026", "2026-02-17"),
        ("17-10-26", "2026-10-17"),
        ("11/10", "2026-10-11"),  # sans année : celle du fichier, jour en premier
        ("1/2", "2026-02-01"),
        ("31/02", None),
        ("2026-13-01", None),
        ("bientôt", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_date(raw, expected):
    assert load_activity.parse_date(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (7920, 7920.0),
        (1200.5, 1200.5),
        ("2910", 2910.0),
        ("8 330€", 8330.0),
        ("1 548,72 €", 1548.72),
        ("4760 €", 4760.0),
        ("environ 500", None),
        ("1.548,72", None),  # ambigu : reste inconnu, jamais deviné
        ("", None),
        (None, None),
    ],
)
def test_parse_amount(raw, expected):
    assert load_activity.parse_amount(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("5.5 RGE", 5.5),
        ("5,5", 5.5),
        ("10%", 10),
        ("20", 20),
        ("?", None),
        (None, None),
    ],
)
def test_parse_tva(raw, expected):
    assert load_activity.parse_tva(raw) == expected


def test_job_date_uses_iso_week_of_2026():
    assert load_activity.job_date("S2", "mer") == "2026-01-07"
    assert load_activity.job_date("s10", "Lundi") == "2026-03-02"
    assert load_activity.job_date(" S53 ", "dim") == "2027-01-03"


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "reel.db"
    init_db(path)
    connection = connect(path)
    yield connection
    connection.close()


def test_load_statuses_raw_values_and_unknowns(conn):
    quotes = [
        quote("A1", statut="à refaire"),
        quote("A2", statut="relancé 2x"),
        quote("A3", statut="SIGNE"),
        quote("A4", statut="perdu"),
        quote("A5", statut="ok"),
        quote("A6", statut=None),
        quote("A7", date="n'importe quoi", montant="à voir", statut="envoyé"),
        quote("A8", date="11/10", montant="8 330€"),
    ]
    load_activity.load(conn, quotes, [])
    rows = {r["reference"]: r for r in conn.execute("SELECT * FROM tickets")}
    steps = {ref: r["step"] for ref, r in rows.items()}
    assert steps == {
        "A1": "a_faire",
        "A2": "envoye",
        "A3": "accepte",
        "A4": "refuse",
        "A5": "a_clarifier",
        "A6": "a_clarifier",
        "A7": "envoye",
        "A8": "a_clarifier",
    }
    assert rows["A3"]["source_status"] == "SIGNE"
    # Illisible : inconnu (NULL, jamais 0), texte d'origine gardé.
    assert rows["A7"]["date"] is None
    assert rows["A7"]["date_raw"] == "n'importe quoi"
    assert rows["A7"]["amount_ht"] is None
    assert rows["A7"]["amount_raw"] == "à voir"
    # Lisible mais écrit autrement : valeur au bon format et texte d'origine.
    assert rows["A8"]["date"] == "2026-10-11"
    assert rows["A8"]["date_raw"] == "11/10"
    assert rows["A8"]["amount_ht"] == 8330.0
    assert rows["A8"]["amount_raw"] == "8 330€"
    # Déjà au bon format : pas de texte d'origine en double.
    assert rows["A1"]["date_raw"] is None
    assert rows["A1"]["amount_raw"] is None
    lines = conn.execute(
        "SELECT label, quantity, amount_ht FROM ticket_lines WHERE ticket_id = ? ORDER BY rank",
        (rows["A1"]["id"],),
    ).fetchall()
    assert [tuple(line) for line in lines] == [
        ("Fenêtre alu", None, None),
        ("Volet roulant", None, None),
    ]


def test_load_applies_explicit_tableur_tva(conn):
    load_activity.load(conn, [
        quote("A1", **{"TVA?": "5.5 RGE"}),
        quote("A2", **{"TVA?": "?"}),
    ], [])

    rows = {r["reference"]: r for r in conn.execute("SELECT * FROM tickets")}
    rules = {
        r["ticket_id"]: (r["rule_code"], r["rate_pct"], r["source"])
        for r in conn.execute("SELECT * FROM applied_rules")
    }
    assert rules[rows["A1"]["id"]] == ("TABLEUR", 5.5, "Suivi des devis de Bruno")
    assert rows["A2"]["id"] not in rules


def test_load_merges_client_written_in_capitals(conn):
    quotes = [
        quote("B1", client="Mme Exemple"),
        quote("B2", client="MME EXEMPLE"),
        quote("B3", client="Mme Exemple"),
        quote("B4", client="M. Autre"),
    ]
    load_activity.load(conn, quotes, [])
    names = [r["name"] for r in conn.execute("SELECT name FROM clients ORDER BY id")]
    assert names == ["Mme Exemple", "M. Autre"]
    assert (
        conn.execute("SELECT COUNT(DISTINCT client_id) FROM tickets").fetchone()[0] == 2
    )


def test_load_skips_doublon_line_and_notes_it(conn):
    quotes = [
        quote("C1", remarque="doublon ?"),
        quote("C1", remarque="DOUBLON", _source={"ligne": 9}),
        quote("C2"),
    ]
    load_activity.load(conn, quotes, [])
    refs = [r[0] for r in conn.execute("SELECT reference FROM tickets ORDER BY id")]
    assert refs == ["C1", "C2"]
    first = conn.execute(
        "SELECT duplicate_possible FROM tickets WHERE reference = 'C1'"
    )
    assert first.fetchone()[0] == 1
    assert (
        conn.execute(
            "SELECT duplicate_possible FROM tickets WHERE reference = 'C2'"
        ).fetchone()[0]
        == 0
    )
    notes = [
        r[0]
        for r in conn.execute(
            "SELECT h.text FROM ticket_history h JOIN tickets t ON t.id = h.ticket_id "
            "WHERE t.reference = 'C1' AND h.text LIKE '%non importée%'"
        )
    ]
    assert len(notes) == 1
    assert "Ligne 9" in notes[0]


def test_load_floor_without_lift_is_known_only_when_written(conn):
    quotes = [
        quote("D1", remarque="3e étage sans asc."),
        quote("D2", remarque="client veut remise"),
        quote("D3"),
    ]
    load_activity.load(conn, quotes, [])
    flags = {
        r["reference"]: r["etage_sans_ascenseur"]
        for r in conn.execute("SELECT reference, etage_sans_ascenseur FROM tickets")
    }
    assert flags == {"D1": 1, "D2": None, "D3": None}  # inconnu, jamais 0
    raw = conn.execute(
        "SELECT chantier_raw FROM tickets WHERE reference = 'D1'"
    ).fetchone()[0]
    assert "3e étage sans asc." in raw


def test_load_planning_dates_and_hours(conn):
    jobs = [
        job(semaine="S2", jour="mer"),
        job(semaine="S10", jour="Lundi", **{"heures prévues": 6.5}),
    ]
    load_activity.load(conn, [quote("E1")], jobs)
    rows = conn.execute(
        "SELECT job_date, team, client, place, work, planned_hours FROM jobs ORDER BY id"
    ).fetchall()
    assert [r["job_date"] for r in rows] == ["2026-01-07", "2026-03-02"]
    assert rows[1]["planned_hours"] == 6.5
    assert rows[0]["team"] == "Equipe A"


@pytest.fixture
def source(monkeypatch, tmp_path):
    """Fichiers sources inventés, base dans un dossier temporaire, mode réel."""
    path = tmp_path / "reel.db"
    monkeypatch.setenv("DATABASE_PATH", str(path))
    monkeypatch.setenv("DATA_MODE", "reel")
    data = {"suivi_devis": [quote("F1"), quote("F2")], "planning": [job()]}
    monkeypatch.setattr(load_activity, "_read", lambda name: data[name])
    return path


def test_main_loads_into_empty_database(source, capsys):
    assert load_activity.main() == 0
    assert "2 tickets, 1 clients, 1 poses" in capsys.readouterr().out
    conn = connect(source)
    try:
        assert conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 2
        mode = conn.execute("SELECT value FROM meta WHERE key = 'data_mode'").fetchone()
        assert mode[0] == "reel"
    finally:
        conn.close()


def test_main_refuses_when_database_already_has_tickets(source, capsys):
    assert load_activity.main() == 0
    capsys.readouterr()
    assert load_activity.main() == 1
    assert "contient déjà des tickets" in capsys.readouterr().err
    conn = connect(source)
    try:
        assert conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 1
    finally:
        conn.close()


@pytest.mark.parametrize("mode", ["demo", "prod"])
def test_main_refuses_unless_data_mode_is_reel(source, monkeypatch, capsys, mode):
    monkeypatch.setenv("DATA_MODE", mode)
    assert load_activity.main() == 1
    assert "DATA_MODE=reel" in capsys.readouterr().err
    assert not source.exists()
