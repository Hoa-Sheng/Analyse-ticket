"""Fichiers déposés dans l'application (docs/api_contrat.md, section Imports).

Une note de chantier devient un devis à compléter : le LLM la lit comme pour le pré-devis,
le code chiffre ce qu'il peut, et tout ce qui manque reste une question pour Bruno. La note
brute est gardée à côté du devis.

Une facture fournisseur scannée est lue par l'OCR de l'ingestion (ingestion/import_sources.py),
sans LLM. Les valeurs lues ne sont jamais corrigées ; les lectures douteuses sont gardées
dans `to_check`.
"""

import hashlib
import importlib.util
import json
import sqlite3
from datetime import date, datetime
from decimal import Decimal
from functools import cache
from types import ModuleType
from typing import Any

from app.clock import now_iso, today
from app.config import REPO_ROOT
from app.db import tickets as tickets_db
from app.db.connection import fold, to_db_bool, transaction
from app.services import llm
from app.services.graph import Graphe
from app.services.missing import CHANTIER_FIELDS
from app.services.pre_devis import chiffrer, extraire, tva_du_devis
from app.services.text import fmt_pct

CLIENT_INCONNU = "Client à préciser"


class DejaImporte(Exception):
    def __init__(self, kind: str, existing_id: int, reference: str | None = None) -> None:
        super().__init__(kind)
        self.kind, self.existing_id, self.reference = kind, existing_id, reference


class OcrIndisponible(Exception):
    pass


def empreinte(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------- Notes de chantier ----------

def _client_id(conn: sqlite3.Connection, name: str | None) -> int:
    """Client existant au même nom (sans accents ni majuscules), sinon un nouveau client."""
    name = (name or "").strip() or CLIENT_INCONNU
    row = conn.execute("SELECT id FROM clients WHERE fold(name) = ?", (fold(name),)).fetchone()
    if row:
        return row["id"]
    return conn.execute("INSERT INTO clients (name) VALUES (?)", (name,)).lastrowid


def _reference(conn: sqlite3.Connection, jour: date) -> str:
    prefix = f"NC-{jour.year}-"
    rows = conn.execute("SELECT reference FROM tickets WHERE reference LIKE ?", (prefix + "%",)).fetchall()
    numbers = [int(r["reference"].removeprefix(prefix)) for r in rows if r["reference"].removeprefix(prefix).isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def _sujet(fiche: dict) -> str:
    labels = [line["label"] for line in fiche["lines"] if line["label"]]
    if not labels:
        return "Note de chantier à lire"
    return labels[0] if len(labels) == 1 else f"{labels[0]} (+ {len(labels) - 1} autre{'s' if len(labels) > 2 else ''})"


def _depose(fiche: dict) -> int | None:
    """La dépose se répond par ligne ; le devis ne la connaît que si toutes les lignes disent la même chose."""
    values = {item.get("depose_integrale") for item in fiche["extraction"]["items"]}
    return to_db_bool(values.pop()) if len(values) == 1 else None


def _tva_appliquee(fiche: dict) -> tuple[str, float, str | None, str | None] | None:
    """TVA applicable à l'ensemble du ticket, quand le pré-devis n'a qu'une règle/taux."""
    if not fiche["totals"]["complete"]:
        return None

    candidates = []
    for line in fiche["lines"]:
        candidate = next(
            (c for c in line["candidates"] if c["product_ref"] == line["selected_ref"]),
            None,
        )
        if candidate is None or candidate["tva"]["status"] != "determine":
            return None
        candidates.append(candidate)

    if not candidates:
        return None
    identities = {(c["tva"]["rule_code"], c["pricing"]["tva_pct"]) for c in candidates}
    if len(identities) != 1:
        return None

    rule_code, rate = next(iter(identities))
    if rule_code is None or rate is None:
        return None
    mentions = {c["tva"].get("mention") for c in candidates}
    mention = next(iter(mentions)) if len(mentions) == 1 else None
    sources = list(dict.fromkeys(
        source.get("label") if isinstance(source, dict) else str(source)
        for c in candidates
        for source in c["tva"].get("sources", [])
        if source is not None
    ))
    return rule_code, rate, mention, " ; ".join(sources) if sources else None


def importer_note(conn: sqlite3.Connection, filename: str, text: str,
                  client_llm: llm.LLMClient, graphe: Graphe) -> dict[str, Any]:
    fingerprint = empreinte(text.strip().encode("utf-8"))
    deja = conn.execute(
        "SELECT n.ticket_id, t.reference FROM site_notes n JOIN tickets t ON t.id = n.ticket_id "
        "WHERE n.fingerprint = ?", (fingerprint,)).fetchone()
    if deja:
        raise DejaImporte("note", deja["ticket_id"], deja["reference"])

    # Le LLM est appelé hors transaction : la base n'est pas verrouillée pendant qu'il lit.
    extraction = extraire(text, client_llm)
    fiche = chiffrer(extraction, graphe.referentiel(), graphe.aujourd_hui())
    jour = today()   # date du devis : celle de l'application (date de démonstration en mode démo)
    # « À clarifier » veut dire « étape d'origine inconnue » (vieux devis du tableur) : une note
    # neuve est un devis à faire, avec des informations manquantes tant que des questions restent.
    step = "info_manquante" if fiche["missing"] or fiche["to_clarify"] else "a_faire"
    chantier = fiche["chantier"]
    types = {line["type"] for line in fiche["lines"]}
    # Un devis sans ouvrage d'agencement n'est pas un agencement de mobilier pur ; avec, on demande.
    agencement = None if "agencement" in types or not types else 0
    at = now_iso()

    with transaction(conn):
        deja = conn.execute("SELECT ticket_id FROM site_notes WHERE fingerprint = ?", (fingerprint,)).fetchone()
        if deja:   # même note déposée deux fois pendant que le LLM lisait la première
            raise DejaImporte("note", deja["ticket_id"])
        client_id = _client_id(conn, fiche["client"]["value"])
        reference = _reference(conn, jour)
        age = chantier["age_logement_ans"]["value"]
        ticket_id = conn.execute(
            "INSERT INTO tickets (reference, client_id, subject, step, source_status, date, amount_ht, "
            "age_logement_ans, local_professionnel, agencement_mobilier_pur, depose_integrale, "
            "etage_sans_ascenseur, hyper_centre_abf, chantier_raw) "
            "VALUES (?, ?, ?, ?, 'note de chantier', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (reference, client_id, _sujet(fiche), step, jour.isoformat(), fiche["totals"]["amount_ht"],
             None if age is None else int(age), to_db_bool(chantier["local_professionnel"]["value"]), agencement,
             _depose(fiche), to_db_bool(chantier["etage_sans_ascenseur"]["value"]),
             to_db_bool(chantier["hyper_centre_abf"]["value"]),
             json.dumps({"extraction": fiche["extraction"]}, ensure_ascii=False)),
        ).lastrowid
        for line in fiche["lines"]:
            label = f"{line['label']} ({line['room']})" if line["room"] else line["label"]
            conn.execute(
                "INSERT INTO ticket_lines (ticket_id, rank, label, quantity, amount_ht, product_ref, mapping_status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ticket_id, line["rank"], label or "Ouvrage à préciser", line["quantity"]["value"],
                 line["amount_ht"], line["selected_ref"], "a_valider" if line["selected_ref"] else "aucun"),
            )
        # Les informations du chantier sont des colonnes du devis (NULL = à demander) ; le reste
        # (Sw d'un produit...) est une question à part.
        autres = [m for m in fiche["missing"] if m["information"] not in CHANTIER_FIELDS]
        for m in autres:
            conn.execute(
                "INSERT INTO ticket_missing (ticket_id, information, reason, question, input, choices) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (ticket_id, m["information"], m["reason"], m["question"], m["input"],
                 json.dumps(m.get("choices", []), ensure_ascii=False)),
            )
        conn.execute("INSERT INTO site_notes (ticket_id, filename, text, fingerprint, imported_at) "
                     "VALUES (?, ?, ?, ?, ?)", (ticket_id, filename, text, fingerprint, at))
        tva_appliquee = _tva_appliquee(fiche)
        if tva_appliquee is not None:
            rule_code, rate, mention, source = tva_appliquee
            conn.execute(
                "INSERT INTO applied_rules (ticket_id, rule_code, rate_pct, mention, source, applied_on) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (ticket_id, rule_code, rate, mention, source, at),
            )
        historique = [f"Devis créé depuis la note de chantier « {filename} »."]
        tva = tva_du_devis(fiche)
        if tva:
            tickets_db.apply_rule(conn, ticket_id, tva, jour.isoformat())
            historique.append(f"Taux de TVA calculé : {fmt_pct(tva['rate_pct'])} ({tva['rule_code']}).")
        historique += [f"À clarifier : {point}" for point in fiche["to_clarify"]]
        historique += [f"Hors devis : {point}" for point in fiche["off_quote"]]
        for texte in historique:
            conn.execute("INSERT INTO ticket_history (ticket_id, at, actor, kind, text) "
                         "VALUES (?, ?, 'serveur', 'import', ?)", (ticket_id, at, texte))

    return {
        "ticket_id": ticket_id,
        "reference": reference,
        "step": step,
        "client": fiche["client"]["value"],
        "subject": _sujet(fiche),
        "lines": len(fiche["lines"]),
        "lines_priced": sum(1 for line in fiche["lines"] if line["amount_ht"] is not None),
        "questions": len(fiche["missing"]),
        "to_clarify": fiche["to_clarify"],
    }


# ---------- Factures fournisseurs ----------

@cache
def _ingestion() -> ModuleType:
    """Le module d'ingestion est hors du paquet `app` : on le charge par son chemin, comme les tests."""
    spec = importlib.util.spec_from_file_location("import_sources", REPO_ROOT / "ingestion" / "import_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lire_facture(image: bytes) -> dict:
    sources = _ingestion()
    try:
        return sources.parse_facture(sources.run_ocr(image, 6), sources.run_ocr(image, 11))
    except SystemExit as error:   # Tesseract absent : l'ingestion arrête le script, ici on répond 503
        raise OcrIndisponible(str(error)) from None


def _nombre(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def _date_iso(raw: str | None) -> str | None:
    try:
        return datetime.strptime(raw, "%d/%m/%Y").date().isoformat() if raw else None
    except ValueError:
        return None


def importer_facture(conn: sqlite3.Connection, filename: str, image: bytes) -> dict[str, Any]:
    fingerprint = empreinte(image)
    deja = conn.execute("SELECT id FROM supplier_invoices WHERE fingerprint = ?", (fingerprint,)).fetchone()
    if deja:
        raise DejaImporte("facture", deja["id"])
    lue = lire_facture(image)
    with transaction(conn):
        invoice_id = conn.execute(
            "INSERT INTO supplier_invoices (filename, fingerprint, number, supplier, address, invoice_date, client, "
            "total_ht, tva_pct, tva_amount, total_ttc, mention, to_check, raw_text, imported_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (filename, fingerprint, lue["numero"], lue["fournisseur"], lue["adresse"], _date_iso(lue["date"]),
             lue["client"], _nombre(lue["total_ht"]), _nombre(lue["taux_tva_pct"]), _nombre(lue["tva"]),
             _nombre(lue["ttc"]), lue["mention"], json.dumps(lue["a_verifier"], ensure_ascii=False),
             json.dumps(lue["textes_bruts"], ensure_ascii=False), now_iso()),
        ).lastrowid
        for line in lue["lignes"]:
            conn.execute(
                "INSERT INTO supplier_invoice_lines (invoice_id, rank, product_ref, label, quantity, quantity_raw, "
                "quantity_computed, unit_price_ht) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (invoice_id, line["rang"], line["ref"], line["designation"], line["quantite"], line["quantite_lue"],
                 int(line["recalculee"]), _nombre(line["prix_unitaire_ht"])),
            )
    return get_facture(conn, invoice_id)


def _facture(row: sqlite3.Row, lines: list[sqlite3.Row]) -> dict[str, Any]:
    return {
        "id": row["id"], "filename": row["filename"], "number": row["number"], "supplier": row["supplier"],
        "invoice_date": row["invoice_date"], "client": row["client"], "total_ht": row["total_ht"],
        "tva_pct": row["tva_pct"], "tva_amount": row["tva_amount"], "total_ttc": row["total_ttc"],
        "mention": row["mention"], "to_check": json.loads(row["to_check"]), "imported_at": row["imported_at"],
        "lines": [{"rank": li["rank"], "product_ref": li["product_ref"], "label": li["label"],
                   "quantity": li["quantity"], "quantity_raw": li["quantity_raw"],
                   "quantity_computed": bool(li["quantity_computed"]), "unit_price_ht": li["unit_price_ht"]}
                  for li in lines],
    }


def get_facture(conn: sqlite3.Connection, invoice_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM supplier_invoices WHERE id = ?", (invoice_id,)).fetchone()
    lines = conn.execute("SELECT * FROM supplier_invoice_lines WHERE invoice_id = ? ORDER BY rank",
                         (invoice_id,)).fetchall()
    return _facture(row, lines)


def list_factures(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM supplier_invoices ORDER BY imported_at DESC, id DESC").fetchall()
    return [get_facture(conn, row["id"]) for row in rows]

