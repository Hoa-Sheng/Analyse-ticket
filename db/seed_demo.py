"""Données de démonstration INVENTÉES (clients, villes, emails @example.com, montants).

Usage : python db/seed_demo.py [--reset]
Refusé si DATA_MODE n'est pas « demo ». --reset efface le fichier de démonstration puis le recrée.
Le jour de référence des données est 2026-12-17 : lancer l'API avec DEMO_TODAY=2026-12-17.
Si APP_PASSWORD est rempli, crée aussi le compte « bruno » avec ce mot de passe.
"""

import argparse
import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import get_settings
from app.db.connection import connect, init_db
from app.services import emails as email_service
from app.services.auth import create_account
from app.services.text import build_email

DEMO_DAY = date(2026, 12, 17)
DEMO_ACCOUNT = "bruno"
APPLIED_ON = "2026-12-16"

# code -> (taux, mention, source). Textes de démonstration.
RULES = {
    "RGE-PORTE-03": (
        5.5,
        "Attestation de TVA à taux réduit à fournir.",
        "CGI Art. 278-0 bis A",
    ),
    "RGE-BAIE-02": (
        5.5,
        "Attestation de TVA à taux réduit à fournir.",
        "CGI Art. 278-0 bis A",
    ),
    "RGE-VOLET-04": (
        5.5,
        "Attestation de TVA à taux réduit à fournir.",
        "CGI Art. 278-0 bis A",
    ),
    "TVA-RENO-STD-05": (10.0, None, "CGI Art. 279-0 bis"),
    "TVA-NEUF-AGENC-06": (20.0, None, "CGI Art. 278"),
}

CLIENTS = {  # id: (nom, email)
    1: ("Famille Marchetti", "marchetti@example.com"),
    2: ("SCI Les Tilleuls", "contact@tilleuls.example.com"),
    3: ("Isabelle Verdier", "i.verdier@example.com"),
    4: ("Boulangerie Castaing", None),
    5: ("Philippe Garnier", "p.garnier@example.com"),
    6: ("Lemoine-Duval", "ld@example.com"),
    7: ("Cabinet Vasseur Kinésithérapie", "accueil@vasseur.example.com"),
    8: ("Famille Okonkwo", "okonkwo@example.com"),
    9: ("Hélène Rossignol", "h.rossignol@example.com"),
    10: ("Syndic Résidence Les Embruns", None),
    11: ("Gaël Berthelot", "g.berthelot@example.com"),
    12: ("Association Les Jardins de Lormont", "jardins@example.com"),
}

PORTE = ("Porte d'entrée alu", "KL-PORTE-ALU-03")
BAIE = ("Baie coulissante alu 240", "KL-BAIE-ALU-02")
VOLET = ("Volet roulant électrique", "VR-ELEC-SOMFY-09")
VOLET_SOL = ("Volet roulant solaire", "VR-SOLAIRE-BUB-08")
FEN_PVC = ("Fenêtre PVC 2 vantaux", "PVC-FEN-CONF-04")
FEN_ALU = ("Fenêtre alu 2 vantaux", "KL-FEN-ALU-01")
DRESSING = ("Dressing sur mesure", "AGENC-DRESSING-10")
PORTE_BOIS = ("Porte d'entrée bois massif", "BOIS-PORTE-MASSIF-07")
PORTE_FEN = ("Porte-fenêtre PVC", "PVC-PORTE-FEN-05")

LONG_SUBJECT = (
    "Remplacement complet des menuiseries de la maison : volets roulants électriques sur toutes les ouvertures du rez-de-chaussée "
    "et de l'étage, dépose des anciens coffres, reprise des tableaux et des appuis, finitions intérieures et extérieures, "
    "évacuation des gravats et nettoyage du chantier, avec passage de l'électricien pour les alimentations"
)
LONG_LABEL = (
    "Fourniture et pose d'un ensemble de menuiseries extérieures comprenant le cadre, les vantaux, les joints, la quincaillerie, "
    "les finitions en atelier, les retouches de peinture sur site et la remise en état des embrasures après dépose de l'ancien ouvrage"
)

# Quantité par ticket. Les autres restent inconnues : l'objet du devis ne la donne pas.
QUANTITIES = {2: 4, 5: 6, 6: 3, 13: 2} | dict.fromkeys(
    (1, 3, 4, 9, 10, 11, 12, 14, 15, 16, 18, 20, 21, 23), 1
)

# id, client, ville, objet, étape, statut d'origine, date, date brute, envoi, montant, montant brut, TVA brute, doublon,
# chantier (âge, local pro, agencement, dépose, étage, centre), lignes, règle appliquée
Ticket = dict


TICKETS: list[Ticket] = [
    {
        "id": 1,
        "client": 1,
        "city": "Bordeaux",
        "subject": "Remplacement porte d'entrée alu",
        "step": "a_clarifier",
        "src": "",
        "date": "2026-11-24",
        "amount": 2150,
        "tva_raw": "",
        "chantier": (None,) * 6,
        "lines": [PORTE],
    },
    {
        "id": 2,
        "client": 2,
        "city": "Mérignac",
        "subject": "Quatre fenêtres PVC 2 vantaux",
        "step": "a_clarifier",
        "src": "ok",
        "date": "2026-11-18",
        "amount": 2448,
        "tva_raw": "10 %",
        "chantier": (None,) * 6,
        "lines": [FEN_PVC],
    },
    {
        "id": 3,
        "client": 6,
        "city": "Talence",
        "subject": "Baie coulissante alu 240",
        "step": "a_clarifier",
        "src": "en attente",
        "date": "2026-12-02",
        "amount": 2380,
        "tva_raw": "5,5 %",
        "chantier": (30, 0, 0, None, None, None),
        "lines": [BAIE],
        "rule": "RGE-BAIE-02",
    },
    {
        "id": 4,
        "client": 5,
        "city": "Arcachon",
        "subject": "Porte d'entrée alu, logement de 12 ans",
        "step": "a_faire",
        "src": "à refaire",
        "date": "2026-12-05",
        "amount": 2150,
        "tva_raw": "5,5 %",
        "chantier": (12, 0, 0, None, None, None),
        "lines": [PORTE],
        "rule": "RGE-PORTE-03",
    },
    {
        "id": 5,
        "client": 6,
        "city": "Talence",
        "subject": "Six volets roulants électriques",
        "step": "a_faire",
        "src": "à refaire",
        "date": "2026-12-08",
        "amount": 3170,
        "tva_raw": "5,5 %",
        "chantier": (8, 0, 0, None, None, None),
        "lines": [VOLET],
        "rule": "RGE-VOLET-04",
    },
    {
        "id": 6,
        "client": 8,
        "city": "Gradignan",
        "subject": "Trois fenêtres alu 2 vantaux",
        "step": "en_cours",
        "src": "",
        "date": "2026-12-09",
        "amount": 1860,
        "tva_raw": "?",
        "chantier": (15, 0, 0, None, None, None),
        "lines": [FEN_ALU],
        "extra": [
            (
                "sw",
                "Le taux de TVA dépend du facteur solaire (Sw) de la fenêtre, qui n'est pas connu.",
                "Quel est le facteur solaire (Sw) de la fenêtre ?",
                "nombre",
            )
        ],
    },
    {
        "id": 7,
        "client": 4,
        "city": "Libourne",
        "subject": "Fenêtres PVC de la boutique",
        "step": "en_cours",
        "src": "",
        "date": "2026-12-10",
        "amount": 4120,
        "tva_raw": "20 %",
        "chantier": (10, 1, 0, None, None, None),
        "lines": [FEN_PVC],
        "rule": "TVA-NEUF-AGENC-06",
    },
    {
        "id": 8,
        "client": 9,
        "city": "Saint-Médard-en-Jalles",
        "subject": "Volets roulants solaires",
        "step": "en_cours",
        "src": "",
        "date": "2026-12-11",
        "amount": 2745,
        "tva_raw": "10 %",
        "chantier": (5, 0, 0, None, None, None),
        "lines": [VOLET_SOL],
        "rule": "TVA-RENO-STD-05",
    },
    {
        "id": 9,
        "client": 11,
        "city": "Cenon",
        "subject": "Porte d'entrée alu avec seuil",
        "step": "info_manquante",
        "src": "",
        "date": "2026-12-03",
        "amount": 2150,
        "tva_raw": "?",
        "chantier": (None, 0, 0, None, None, None),
        "lines": [PORTE],
        "email": ("demande_info", "brouillon"),
        "questions": ["Quel est l'âge du logement, en années ?"],
    },
    {
        "id": 10,
        "client": 12,
        "city": "Lormont",
        "subject": "Dressing sur mesure local associatif",
        "step": "info_manquante",
        "src": "",
        "date": "2026-12-04",
        "amount": None,
        "amount_raw": "12?0",
        "tva_raw": "20 %",
        "chantier": (None, 0, 1, None, None, None),
        "lines": [DRESSING],
        "rule": "TVA-NEUF-AGENC-06",
    },
    {
        "id": 11,
        "client": 1,
        "city": "Bordeaux",
        "subject": "Porte d'entrée alu",
        "step": "a_valider",
        "src": "",
        "date": "2026-12-12",
        "amount": 2150,
        "tva_raw": "5,5 %",
        "chantier": (20, 0, 0, None, None, None),
        "lines": [PORTE],
        "rule": "RGE-PORTE-03",
        "email": ("envoi_devis", "brouillon"),
    },
    {
        "id": 12,
        "client": 3,
        "city": "Pessac",
        "subject": "Baie coulissante alu 240",
        "step": "a_valider",
        "src": "",
        "date": "2026-12-12",
        "amount": 2380,
        "tva_raw": "5,5 %",
        "chantier": (30, 0, 0, None, None, None),
        "lines": [BAIE],
        "rule": "RGE-BAIE-02",
        "email": ("envoi_devis", "valide"),
    },
    {
        "id": 13,
        "client": 8,
        "city": "Gradignan",
        "subject": "Deux volets roulants électriques",
        "step": "envoye",
        "src": "envoyé",
        "date": "2026-12-14",
        "sent": "2026-12-14",
        "amount": 1420,
        "tva_raw": "5,5 %",
        "chantier": (8, 0, 0, None, None, None),
        "lines": [VOLET],
        "rule": "RGE-VOLET-04",
        "email": ("envoi_devis", "envoye"),
    },
    {
        "id": 14,
        "client": 2,
        "city": "Mérignac",
        "subject": "Porte d'entrée alu",
        "step": "envoye",
        "src": "envoyé",
        "date": "2026-11-20",
        "sent": "2026-11-20",
        "amount": 2150,
        "tva_raw": "5,5 %",
        "chantier": (40, 0, 0, None, None, None),
        "lines": [PORTE],
        "rule": "RGE-PORTE-03",
    },
    {
        "id": 15,
        "client": 4,
        "city": "Libourne",
        "subject": "Porte-fenêtre PVC de la boutique",
        "step": "envoye",
        "src": "envoyé",
        "date": "2026-12-01",
        "sent": "2026-12-01",
        "amount": 1980,
        "tva_raw": "20 %",
        "chantier": (10, 1, 0, None, None, None),
        "lines": [PORTE_FEN],
        "rule": "TVA-NEUF-AGENC-06",
        "email": ("relance", "brouillon"),
    },
    {
        "id": 16,
        "client": 5,
        "city": "Arcachon",
        "subject": "Baie coulissante alu 240",
        "step": "envoye",
        "src": "relancé 2x",
        "date": "2026-11-27",
        "sent": "2026-11-27",
        "amount": 2380,
        "tva_raw": "5,5 %",
        "chantier": (25, 0, 0, None, None, None),
        "lines": [BAIE],
        "rule": "RGE-BAIE-02",
        "email": ("relance", "echec"),
    },
    {
        "id": 17,
        "client": 6,
        "city": "Talence",
        "subject": "Volets roulants électriques",
        "step": "envoye",
        "src": "envoyé",
        "date": None,
        "date_raw": "05/12",
        "amount": 1425,
        "tva_raw": "5,5 %",
        "chantier": (9, 0, 0, None, None, None),
        "lines": [VOLET],
        "rule": "RGE-VOLET-04",
    },
    {
        "id": 18,
        "client": 2,
        "city": "Mérignac",
        "subject": "Porte d'entrée alu",
        "step": "envoye",
        "src": "envoyé",
        "date": "2026-11-20",
        "sent": "2026-11-20",
        "amount": 2150,
        "tva_raw": "5,5 %",
        "chantier": (40, 0, 0, None, None, None),
        "lines": [PORTE],
        "rule": "RGE-PORTE-03",
        "dup": 1,
    },
    {
        "id": 19,
        "client": 9,
        "city": "Saint-Médard-en-Jalles",
        "subject": "Volets roulants électriques",
        "step": "accepte",
        "src": "signé",
        "date": "2026-11-10",
        "sent": "2026-11-10",
        "amount": 1980,
        "tva_raw": "5,5 %",
        "chantier": (7, 0, 0, None, None, None),
        "lines": [VOLET],
        "rule": "RGE-VOLET-04",
    },
    {
        "id": 20,
        "client": 11,
        "city": "Cenon",
        "subject": "Porte d'entrée bois massif",
        "step": "accepte",
        "src": "SIGNE",
        "date": "2026-11-05",
        "sent": "2026-11-05",
        "amount": 3290,
        "tva_raw": "5,5 %",
        "chantier": (40, 0, 0, None, None, None),
        "lines": [PORTE_BOIS],
        "rule": "RGE-PORTE-03",
    },
    {
        "id": 21,
        "client": 12,
        "city": "Lormont",
        "subject": "Dressing sur mesure",
        "step": "refuse",
        "src": "perdu",
        "date": "2026-10-28",
        "sent": "2026-10-28",
        "amount": 5890,
        "tva_raw": "20 %",
        "chantier": (None, 0, 1, None, None, None),
        "lines": [DRESSING],
        "rule": "TVA-NEUF-AGENC-06",
    },
    {
        "id": 22,
        "client": 8,
        "city": "Gradignan",
        "subject": LONG_SUBJECT,
        "step": "a_faire",
        "src": "à refaire",
        "date": "2026-12-13",
        "amount": 8640,
        "tva_raw": "5,5 %",
        "chantier": (22, 0, 0, 1, 1, None),
        "lines": [VOLET],
        "rule": "RGE-VOLET-04",
    },
    {
        "id": 23,
        "client": 7,
        "city": "Bègles",
        "subject": "Porte-fenêtre du cabinet",
        "step": "en_cours",
        "src": "",
        "date": "2026-12-15",
        "amount": 2890,
        "tva_raw": "20 %",
        "chantier": (18, 1, 0, None, None, None),
        "lines": [(LONG_LABEL, "PVC-PORTE-FEN-05")],
        "rule": "TVA-NEUF-AGENC-06",
    },
    {
        "id": 24,
        "client": 10,
        "city": "Andernos-les-Bains",
        "subject": "Volets battants bois de la résidence",
        "step": "accepte",
        "src": "signé",
        "date": "2026-11-12",
        "sent": "2026-11-12",
        "amount": 1560,
        "tva_raw": "5,5 %",
        "chantier": (35, 0, 0, None, None, None),
        "lines": [("Volet battant bois", None)],
        "extra": [
            (
                "produit_catalogue",
                "Aucun produit du catalogue ne correspond à ce devis.",
                "Quel produit du catalogue correspond au volet battant bois ?",
                "texte",
            )
        ],
    },
]

JOBS = [  # jour, équipe, client, lieu, travaux, heures
    (
        "2026-12-16",
        "Équipe A",
        "Hélène Rossignol",
        "Saint-Médard-en-Jalles",
        "Pose de volets roulants électriques",
        7.0,
    ),
    (
        "2026-12-18",
        "Équipe A",
        "Hélène Rossignol",
        "Saint-Médard-en-Jalles",
        "Finitions et réglages des volets",
        3.5,
    ),
    (
        "2026-12-21",
        "Équipe B",
        "Gaël Berthelot",
        "Cenon",
        "Pose d'une porte d'entrée bois massif",
        6.0,
    ),
    (
        "2026-12-22",
        "Équipe A",
        "Syndic Résidence Les Embruns",
        "Andernos-les-Bains",
        "Pose de volets battants, bâtiment A",
        8.0,
    ),
    (
        "2026-12-23",
        "Équipe A",
        "Syndic Résidence Les Embruns",
        "Andernos-les-Bains",
        "Pose de volets battants, bâtiment B",
        8.0,
    ),
    (
        "2026-12-28",
        "Équipe B",
        "Famille Okonkwo",
        "Gradignan",
        "Dépose des anciens coffres de volets",
        5.0,
    ),
    (
        "2026-12-30",
        "Équipe B",
        "Famille Okonkwo",
        "Gradignan",
        "Pose des volets roulants, rez-de-chaussée",
        7.5,
    ),
    (
        "2027-01-12",
        "Équipe A",
        "Famille Marchetti",
        "Bordeaux",
        "Pose de la porte d'entrée alu",
        4.0,
    ),
]


def seed(conn: sqlite3.Connection) -> None:
    conn.execute("BEGIN")
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('data_mode', 'demo')"
    )
    for cid, (name, mail) in CLIENTS.items():
        conn.execute(
            "INSERT INTO clients (id, name, email) VALUES (?, ?, ?)", (cid, name, mail)
        )
    at = f"{DEMO_DAY - timedelta(days=1)}T08:00:00+00:00"
    for t in TICKETS:
        raw = {}
        rule = t.get("rule")
        conn.execute(
            "INSERT INTO tickets (id, reference, client_id, city, subject, step, source_status, date, date_raw, sent_date, amount_ht, "
            "amount_raw, tva_raw, duplicate_possible, age_logement_ans, local_professionnel, agencement_mobilier_pur, "
            "depose_integrale, etage_sans_ascenseur, hyper_centre_abf, chantier_raw) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                t["id"],
                f"DM-2026-{100 + t['id']}",
                t["client"],
                t["city"],
                t["subject"],
                t["step"],
                t["src"],
                t["date"],
                t.get("date_raw"),
                t.get("sent"),
                t["amount"],
                t.get("amount_raw"),
                t["tva_raw"],
                t.get("dup", 0),
                *t["chantier"],
                json.dumps(raw),
            ),
        )
        for rank, (label, ref) in enumerate(t["lines"], 1):
            conn.execute(
                "INSERT INTO ticket_lines (ticket_id, rank, label, quantity, amount_ht, product_ref, mapping_status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    t["id"],
                    rank,
                    label,
                    QUANTITIES.get(t["id"]),
                    t["amount"],  # chaque devis de démonstration n'a qu'une ligne
                    ref,
                    "valide" if ref else "aucun",
                ),
            )
        for info, reason, question, kind in t.get("extra", []):
            conn.execute(
                "INSERT INTO ticket_missing (ticket_id, information, reason, question, input) VALUES (?, ?, ?, ?, ?)",
                (t["id"], info, reason, question, kind),
            )
        if rule:
            rate, mention, source = RULES[rule]
            conn.execute(
                "INSERT INTO applied_rules (ticket_id, rule_code, rate_pct, mention, source, applied_on) VALUES (?, ?, ?, ?, ?, ?)",
                (t["id"], rule, rate, mention, source, APPLIED_ON),
            )
        conn.execute(
            "INSERT INTO ticket_history (ticket_id, at, actor, kind, text) VALUES (?, ?, 'serveur', 'import', ?)",
            (t["id"], at, "Ticket importé (données de démonstration)."),
        )
        if "email" in t:
            _seed_email(conn, t, rule)
    for day, team, client, place, work, hours in JOBS:
        conn.execute(
            "INSERT INTO jobs (job_date, team, client, place, work, planned_hours) VALUES (?, ?, ?, ?, ?, ?)",
            (day, team, client, place, work, hours),
        )
    conn.execute("COMMIT")


def _seed_email(conn: sqlite3.Connection, t: Ticket, rule: str | None) -> None:
    kind, status = t["email"]
    rate, mention, source = RULES[rule] if rule else (None, None, None)
    subject, body = build_email(
        kind,
        reference=f"DM-2026-{100 + t['id']}",
        client=CLIENTS[t["client"]][0],
        subject=t["subject"],
        city=t["city"],
        amount_ht=t["amount"],
        tva_pct=rate,
        mention=mention,
        quote_date=t["date"],
        questions=t.get("questions", []),
    )
    sent = status == "envoye"
    conn.execute(
        "INSERT INTO emails (id, ticket_id, kind, status, recipient, subject, body, amount_ht, tva_pct, sources, validated_at, "
        "sent_at, simulated, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            t["id"],
            t["id"],
            kind,
            status,
            CLIENTS[t["client"]][1],
            subject,
            body,
            t["amount"],
            rate,
            json.dumps([source] if source else []),
            "2026-12-16T09:00:00+00:00" if status in ("valide", "envoye") else None,
            "2026-12-14T09:30:00+00:00" if sent else None,
            int(sent),
            "Le serveur de messagerie n'a pas répondu. Rien n'a été renvoyé automatiquement."
            if status == "echec"
            else None,
        ),
    )
    if status == "valide":
        row = conn.execute("SELECT * FROM emails WHERE id = ?", (t["id"],)).fetchone()
        conn.execute(
            "UPDATE emails SET fingerprint = ? WHERE id = ?",
            (email_service.fingerprint(row), t["id"]),
        )
    conn.execute(
        "INSERT INTO ticket_history (ticket_id, at, actor, kind, text, email_id) VALUES (?, ?, 'serveur', 'email_cree', ?, ?)",
        (
            t["id"],
            "2026-12-16T09:00:00+00:00",
            "Email de démonstration créé.",
            t["id"],
        ),
    )


def _is_demo_file(path: Path) -> bool:
    """Un fichier peut être effacé s'il porte le marqueur « demo » ou s'il ne contient aucun ticket."""
    conn = sqlite3.connect(path)
    try:
        try:
            if conn.execute(
                "SELECT value FROM meta WHERE key = 'data_mode'"
            ).fetchone() == ("demo",):
                return True
        except sqlite3.Error:
            pass
        try:
            return conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0
        except sqlite3.Error:
            return True
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--reset",
        action="store_true",
        help="efface le fichier de démonstration avant de le recréer",
    )
    args = parser.parse_args()
    settings = get_settings()
    path = settings.database_path
    if settings.data_mode != "demo":
        print(
            "Refusé : mets DATA_MODE=demo et DATABASE_PATH=db/local.db dans .env.",
            file=sys.stderr,
        )
        return 1
    if args.reset and path.exists():
        if not _is_demo_file(path):
            print(
                "Refusé : ce fichier n'est pas un fichier de démonstration.",
                file=sys.stderr,
            )
            return 1
        for suffix in ("", "-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    init_db(path)
    conn = connect(path)
    try:
        if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]:
            print(
                "La base contient déjà des tickets. Utilise --reset pour repartir de zéro.",
                file=sys.stderr,
            )
            return 1
        seed(conn)
        print(f"{len(TICKETS)} tickets de démonstration créés.")
        if settings.app_password:
            create_account(conn, DEMO_ACCOUNT, settings.app_password)
            print(f"Compte « {DEMO_ACCOUNT} » créé (mot de passe : APP_PASSWORD).")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
