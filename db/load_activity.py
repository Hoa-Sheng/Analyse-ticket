"""Charge le suivi des devis et le planning de Bruno (pack fictif) dans la base SQL.

Usage, après python ingestion/import_sources.py : python db/load_activity.py
Il faut DATA_MODE=reel et DATABASE_PATH=db/reel.db dans .env, pour ne pas mélanger avec la démo.
Refusé si la base contient déjà des tickets : le travail fait dans l'application n'est jamais écrasé.

Rien n'est corrigé ni deviné. Une valeur est seulement mise au bon format, et le texte d'origine est
gardé à côté (date_raw, amount_raw, tva_raw, source_status). Ce qui est illisible reste inconnu.
Correspondance des statuts : docs/api_contrat.md §2.
"""

import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings
from app.db.connection import connect, init_db

EXTRACTED = ROOT / "data" / "extracted"
YEAR = (
    2026  # les deux fichiers portent l'année dans leur nom ; 33 dates ne l'écrivent pas
)
STEPS = {
    "à refaire": "a_faire",
    "envoyé": "envoye",
    "relancé 2x": "envoye",
    "signé": "accepte",
    "signe": "accepte",
    "perdu": "refuse",
}  # tout le reste (vide, « ok », « en attente ») est ambigu : a_clarifier
DAYS = {"lun": 1, "mar": 2, "mer": 3, "jeu": 4, "ven": 5, "sam": 6, "dim": 7}
UPPER_FLOOR = "3e étage sans asc."


def parse_date(raw: str | None) -> str | None:
    """« 2026-11-28 », « 17/02/2026 », « 17-10-26 » ou « 11/10 » (jour en premier) → date ISO."""
    text = (raw or "").strip()
    if match := re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", text):
        year, month, day = map(int, match.groups())
    elif match := re.fullmatch(r"(\d\d?)[/-](\d\d?)(?:[/-](\d{4}|\d\d))?", text):
        day, month = int(match[1]), int(match[2])
        year = int(match[3]) % 100 + 2000 if match[3] else YEAR
    else:
        return None
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_amount(raw: str | float | None) -> float | None:
    """7920, « 2910 », « 8 330€ » ou « 1 548,72 € » → nombre. Sinon : inconnu."""
    text = re.sub(r"[\s€]", "", str(raw if raw is not None else "")).replace(",", ".")
    return float(text) if re.fullmatch(r"\d+(\.\d+)?", text) else None


def parse_tva(raw: str | float | None) -> float | None:
    """Taux TVA explicite du tableur (« 5.5 RGE », « 10% », « 20 »)."""
    text = str(raw).strip() if raw is not None else ""
    match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:%\s*)?(?:RGE)?", text, re.IGNORECASE)
    if not match:
        return None
    return float(match[1].replace(",", "."))


def job_date(week: str, day: str) -> str:
    """« S2 » et « mer » → date ISO."""
    number = int(week.strip().lstrip("Ss"))
    return date.fromisocalendar(YEAR, number, DAYS[day.strip().lower()[:3]]).isoformat()


def _raw(original: object, parsed: object) -> str | None:
    return None if original is None or original == parsed else str(original)


def load(conn: sqlite3.Connection, quotes: list[dict], planning: list[dict]) -> None:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    conn.execute("BEGIN")
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('data_mode', 'reel')"
    )

    # « MME PASQUIER » et « Mme Pasquier » sont le même client : on garde l'écriture la plus courante.
    spellings: dict[str, Counter] = {}
    for q in quotes:
        spellings.setdefault(q["client"].lower(), Counter())[q["client"]] += 1
    clients = {
        key: conn.execute(
            "INSERT INTO clients (name) VALUES (?)", (names.most_common(1)[0][0],)
        ).lastrowid
        for key, names in spellings.items()
    }

    def note(ticket_id: int, text: str) -> None:
        conn.execute(
            "INSERT INTO ticket_history (ticket_id, at, actor, kind, text) VALUES (?, ?, 'serveur', 'import', ?)",
            (ticket_id, now, text),
        )

    tickets: dict[str, int] = {}
    for q in quotes:
        reference, remark, line = q["N°"], q["remarque"], q["_source"]["ligne"]
        if (
            remark == "DOUBLON"
        ):  # écrit par Bruno : la ligne copiée ne devient pas un ticket
            note(
                tickets[reference],
                f"Ligne {line} du suivi marquée « DOUBLON » par Bruno : non importée.",
            )
            continue
        day, amount, status = (
            parse_date(q["date"]),
            parse_amount(q["montant"]),
            q["statut"],
        )
        floor = remark == UPPER_FLOOR
        ticket_id = conn.execute(
            "INSERT INTO tickets (reference, client_id, city, subject, step, source_status, date, date_raw, "
            "amount_ht, amount_raw, tva_raw, duplicate_possible, etage_sans_ascenseur, chantier_raw) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                reference,
                clients[q["client"].lower()],
                q["ville"],
                q["objet"],
                STEPS.get((status or "").lower(), "a_clarifier"),
                status,
                day,
                _raw(q["date"], day),
                amount,
                _raw(q["montant"], amount),
                q["TVA?"],
                int(remark == "doublon ?"),
                1 if floor else None,
                json.dumps(
                    {"etage_sans_ascenseur": remark} if floor else {},
                    ensure_ascii=False,
                ),
            ),
        ).lastrowid
        tickets[reference] = ticket_id
        for rank, label in enumerate(q["objet"].split(","), 1):
            conn.execute(
                "INSERT INTO ticket_lines (ticket_id, rank, label, mapping_status) VALUES (?, ?, ?, 'aucun')",
                (ticket_id, rank, label.strip()),
            )
        tva = parse_tva(q["TVA?"])
        if tva is not None:
            conn.execute(
                "INSERT INTO applied_rules "
                "(ticket_id, rule_code, rate_pct, mention, source, applied_on) "
                "VALUES (?, 'TABLEUR', ?, NULL, 'Suivi des devis de Bruno', ?)",
                (ticket_id, tva, now[:10]),
            )
        note(ticket_id, f"Importé du suivi des devis de Bruno, ligne {line}.")
        if remark:
            note(ticket_id, f"Remarque de Bruno dans le suivi : « {remark} ».")
        if q["relance"]:
            note(
                ticket_id,
                f"Colonne « relance » du suivi : « {q['relance']} », sans date.",
            )

    for job in planning:
        conn.execute(
            "INSERT INTO jobs (job_date, team, client, place, work, planned_hours) VALUES (?, ?, ?, ?, ?, ?)",
            (
                job_date(job["semaine"], job["jour"]),
                job["équipe"],
                job["client"],
                job["adresse"],
                job["ouvrage"],
                job["heures prévues"],
            ),
        )
    conn.execute("COMMIT")


def _read(name: str) -> list[dict]:
    return json.loads((EXTRACTED / f"{name}.json").read_text(encoding="utf-8"))[
        "donnees"
    ]


def main() -> int:
    settings = get_settings()
    if settings.data_mode != "reel":
        print(
            "Refusé : mets DATA_MODE=reel et DATABASE_PATH=db/reel.db dans .env.",
            file=sys.stderr,
        )
        return 1
    try:
        quotes, planning = _read("suivi_devis"), _read("planning")
    except FileNotFoundError as error:
        print(
            f"{error.filename} introuvable : lance d'abord python ingestion/import_sources.py",
            file=sys.stderr,
        )
        return 1
    path = settings.database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    init_db(path)
    conn = connect(path)
    try:
        if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]:
            print(
                "La base contient déjà des tickets : rien n'est chargé.",
                file=sys.stderr,
            )
            return 1
        load(conn, quotes, planning)

        def count(table: str) -> int:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

        print(
            f"{count('tickets')} tickets, {count('clients')} clients, {count('jobs')} poses chargés."
        )
        for step, total in conn.execute(
            "SELECT step, COUNT(*) FROM tickets GROUP BY step ORDER BY step"
        ):
            print(f"  {step} : {total}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
