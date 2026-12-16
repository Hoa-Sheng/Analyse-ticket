"""Lit toutes les sources de Bruno et écrit un JSON fidèle par source dans data/extracted/.

Usage : python ingestion/import_sources.py
Prérequis : le pack extrait dans data/input_data/ et Tesseract dans le PATH.

Les valeurs de Bruno ne sont jamais corrigées ici. Seules les erreurs de lecture
de l'OCR le sont, et toute lecture douteuse est listée dans « a_verifier ».
"""
import base64
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "data" / "input_data"
OUTPUT_DIR = ROOT / "data" / "extracted"

XLSX = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
XLSX_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

# Nombre d'enregistrements attendus, comptés dans le pack (graph/ontologie.md §1 et §8).
EXPECTED_COUNTS = {
    "referentiel.produits": 14,
    "referentiel.regles": 9,
    "referentiel.accords": 5,
    "suivi_devis": 98,
    "tarifs_perso": 8,
    "planning": 109,
    "compta": 219,
    "devis_pdf": 5,
    "devis_pdf (lignes)": 20,
    "factures": 6,
    "factures (lignes)": 19,
    "notes": 4,
}

# Erreurs de lecture de Tesseract (modèle anglais, sans accents), vérifiées sur les 6 images.
OCR_FIXES = {
    "enétre": "enêtre",
    "FENETRALU": "FENÊTRALU",
    "Zi des": "ZI des",
    "PAYE": "PAYÉ",
    "(fictif) - ": "(fictif) · ",
}


def find_files(pattern: str) -> list[Path]:
    """Cherche partout sous data/input_data/, quelle que soit la façon d'extraire le pack."""
    files = sorted(INPUT_DIR.rglob(pattern))
    if not files:
        raise FileNotFoundError(f"Aucun fichier « {pattern} » dans {INPUT_DIR}")
    return files


def with_sources(files: list[Path], data: list | dict) -> dict:
    sources = [{"fichier": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in files]
    return {"sources": sources, "donnees": data}


# ---------- Excel et CSV ----------

def date_styles(book: zipfile.ZipFile) -> set[int]:
    """Numéros des styles de cellule qui affichent une date."""
    styles = ET.fromstring(book.read("xl/styles.xml"))
    custom = {int(f.get("numFmtId")) for f in styles.iter(XLSX + "numFmt") if "yy" in f.get("formatCode").lower()}
    formats = custom | set(range(14, 18)) | {22}
    cell_styles = styles.find(XLSX + "cellXfs")
    return {i for i, style in enumerate(cell_styles) if int(style.get("numFmtId", 0)) in formats}


def read_cell(cell: ET.Element, shared: list[str], dates: set[int]) -> str | int | float | None:
    kind, value = cell.get("t", "n"), cell.find(XLSX + "v")
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(XLSX + "t")) or None
    if value is None or value.text is None:
        return None
    if kind == "s":
        return shared[int(value.text)] or None
    if kind != "n":
        return value.text
    if int(cell.get("s", 0)) in dates:
        return (date(1899, 12, 30) + timedelta(days=int(float(value.text)))).isoformat()
    number = float(value.text)
    return int(number) if number.is_integer() else number


def read_sheet(path: Path, sheet: str, header_row: int) -> list[dict]:
    """Lit une seule feuille : les autres (dont « Feuil3 ») ne sont jamais ouvertes."""
    with zipfile.ZipFile(path) as book:
        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in s.iter(XLSX + "t")) for s in strings.iter(XLSX + "si")]
        dates = date_styles(book)
        links = {r.get("Id"): r.get("Target") for r in ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))}
        sheets = {s.get("name"): links[s.get(XLSX_REL + "id")] for s in
                  ET.fromstring(book.read("xl/workbook.xml")).iter(XLSX + "sheet")}
        target = "xl/" + sheets[sheet].lstrip("/").removeprefix("xl/")
        rows = {}
        for row in ET.fromstring(book.read(target)).iter(XLSX + "row"):
            cells = {re.match("[A-Z]+", c.get("r"))[0]: read_cell(c, shared, dates) for c in row.iter(XLSX + "c")}
            rows[int(row.get("r"))] = {column: v for column, v in cells.items() if v is not None}

    header = rows[header_row]
    records = []
    for number, cells in rows.items():
        if number <= header_row or not cells:
            continue
        if extra := cells.keys() - header.keys():
            raise ValueError(f"{path.name}, {sheet}, ligne {number} : colonnes sans titre {sorted(extra)}")
        records.append({name: cells.get(column) for column, name in header.items()}
                       | {"_source": {"fichier": path.name, "feuille": sheet, "ligne": number}})
    return records


def import_referentiel() -> dict:
    [path] = find_files("2-Referentiels-*.xlsx")
    return with_sources([path], {
        "produits": read_sheet(path, "Grille_Tarifs_Fournisseurs", 1),
        "regles": read_sheet(path, "Regles_RGE_2026", 1),
        "accords": read_sheet(path, "Accords_Fournisseurs", 1),
    })


def import_sheet(pattern: str, sheet: str) -> dict:
    """Tableur de Bruno : avertissement en ligne 1, titres en ligne 2."""
    [path] = find_files(pattern)
    return with_sources([path], read_sheet(path, sheet, 2))


def import_compta() -> dict:
    [path] = find_files("export_compta*.csv")
    reader = csv.reader(io.StringIO(path.read_bytes().decode("latin-1"), newline=""), delimiter=";")
    next(reader)  # avertissement « données fictives »
    header = next(reader)
    records = [dict(zip(header, row, strict=True)) | {"_source": {"fichier": path.name, "ligne": reader.line_num}}
               for row in reader]
    return with_sources([path], records)


def import_notes() -> dict:
    files = find_files("note_*.txt")
    return with_sources(files, [{"texte": f.read_bytes().decode("utf-8"), "_source": {"fichier": f.name}}
                                for f in files])


# ---------- Contrôles communs aux devis PDF et aux factures ----------

def amount(text: str | None) -> Decimal | None:
    """« 1 485.00 € » ou « -1548,72 » -> Decimal. « - », vide ou format inattendu -> None."""
    digits = re.sub(r"[\s€]", "", text or "").replace(",", ".")
    return Decimal(digits) if re.fullmatch(r"-?\d+(\.\d+)?", digits) else None


def check_totals(lines_sum: Decimal, ht: Decimal | None, rate: Decimal | None,
                 tva: Decimal | None, ttc: Decimal | None, ttc_gap: Decimal = Decimal(0)) -> list[str]:
    if None in (ht, rate, tva, ttc):
        return ["total HT, TVA ou TTC illisible"]
    problems = []
    if lines_sum != ht:
        problems.append(f"somme des lignes {lines_sum} différente du total HT {ht}")
    if abs(ht * rate / 100 - tva) > Decimal("0.01"):
        problems.append(f"TVA {tva} différente de {rate} % de {ht}")
    if abs(ht + tva - ttc) > ttc_gap:
        problems.append(f"HT + TVA = {ht + tva}, différent du TTC {ttc}")
    return problems


# ---------- Devis PDF ----------

def read_pdf_texts(data: bytes) -> list[tuple[float, float, str]]:
    """Textes du PDF avec leur position (x, y), du haut vers le bas.

    shortcut: lit seulement les PDF simples de ReportLab (ceux du pack) ; passer à pypdf pour d'autres PDF.
    """
    texts = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", data, re.S):
        content = zlib.decompress(base64.a85decode(stream.strip().removesuffix(b"~>"))).decode("latin-1")
        for x, y, raw in re.findall(r"1 0 0 1 ([\d.]+) ([\d.]+) Tm.*?\(((?:\\.|[^\\)])*)\) Tj", content, re.S):
            text = re.sub(r"\\(\d{3})", lambda m: bytes([int(m[1], 8)]).decode("cp1252"), raw)
            texts.append((float(x), float(y), re.sub(r"\\(.)", r"\1", text)))
    return sorted(texts, key=lambda t: (-t[1], t[0]))


def parse_devis(texts: list[tuple[float, float, str]]) -> dict:
    joined = "\n".join(text for _, _, text in texts)

    def field(pattern: str) -> str | None:
        match = re.search(pattern, joined, re.M)
        return match[1].strip() if match else None

    client_y = next((y for _, y, text in texts if text.startswith("Client :")), None)
    total_y = next((y for _, y, text in texts if text.startswith("Total HT")), None)
    if client_y is None or total_y is None:
        return {"lignes": [], "textes_bruts": [t[2] for t in texts], "a_verifier": ["mise en page non reconnue"]}

    # Entre le bloc client et le total : le libellé est à gauche, son montant à droite, à la même hauteur.
    rows: dict[float, list[str]] = {}
    city = None
    for x, y, text in texts:
        if total_y < y < client_y:
            if city is None:
                city = text  # première ligne sous le client
            else:
                rows.setdefault(y, []).append(text)

    lines, problems = [], []
    for rank, parts in enumerate(rows.values(), start=1):
        item = re.fullmatch(r"(\d+) x (.+)", parts[0])
        if len(parts) != 2 or not (item or parts[0].startswith("Pose")):
            problems.append(f"ligne {rank} non reconnue : {parts}")
        lines.append({
            "rang": rank,
            "texte": parts[0],
            "type_ligne": "ouvrage" if item else "pose",
            "quantite": int(item[1]) if item else None,
            "designation": item[2] if item else parts[0],
            "montant_brut": parts[1] if len(parts) > 1 else None,
            "montant_ht": amount(parts[1]) if len(parts) > 1 else None,
        })

    result = {
        "numero": field(r"^DEVIS n° (.+)$"),
        "entete": texts[0][2],
        "client": field(r"^Client : (.+)$"),
        "ville": city,
        "lignes": lines,
        "total_ht": amount(field(r"^Total HT (.+)$")),
        "taux_tva_pct": amount(field(r"^TVA ([\d.]+)%")),
        "tva": amount(field(r"^TVA [\d.]+% (.+)$")),
        "ttc": amount(field(r"^TTC (.+)$")),
        "attestation_tva": field(r"^Attestation TVA réduite : (.+)$"),
        "textes_bruts": [text for _, _, text in texts],
    }
    problems += [f"{key} illisible" for key in ("numero", "client", "ville") if not result[key]]
    problems += check_totals(sum((line["montant_ht"] or Decimal(0) for line in lines), Decimal(0)),
                             result["total_ht"], result["taux_tva_pct"], result["tva"], result["ttc"],
                             # Le texte d'un PDF est exact : un centime d'écart vient du devis, pas de la lecture.
                             ttc_gap=Decimal("0.01"))
    if None not in (result["total_ht"], result["tva"], result["ttc"]):
        result["ecart_ttc"] = result["ttc"] - result["total_ht"] - result["tva"]
    return result | {"a_verifier": problems}


def import_devis_pdf() -> dict:
    files = find_files("devis_*.pdf")
    return with_sources(files, [parse_devis(read_pdf_texts(f.read_bytes())) | {"_source": {"fichier": f.name}}
                                for f in files])


# ---------- Factures scannées ----------

def run_ocr(image: bytes, mode: int) -> str:
    """Passe l'image par l'entrée standard : Tesseract n'ouvre pas les noms de fichiers aux accents abîmés."""
    try:
        done = subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(mode)],
                              input=image, capture_output=True, check=True)
    except FileNotFoundError:
        raise SystemExit("Tesseract est introuvable : l'installer et l'ajouter au PATH (voir README).") from None
    return re.sub(r"[\r\f]", "", done.stdout.decode("utf-8"))


def fix_ocr(text: str) -> str:
    for wrong, right in OCR_FIXES.items():
        text = text.replace(wrong, right)
    return text


def ocr_key(text: str) -> str:
    """Forme de comparaison : sans accents, espaces, tirets ni casse."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub("[^A-Z0-9]", "", ascii_text.upper())


def parse_facture(table_text: str, sparse_text: str) -> dict:
    """Croise deux lectures de la même image : table_text (--psm 6) et sparse_text (--psm 11)."""
    problems = []
    sparse_lines = [line.strip() for line in sparse_text.splitlines() if line.strip()]

    def field(pattern: str, name: str) -> str | None:
        match = re.search(pattern, table_text, re.M)
        if not match:
            problems.append(f"{name} illisible")
            return None
        # Aucun calcul ne protège ces champs : on exige que les deux lectures soient d'accord.
        if not any(ocr_key(match[1]) in ocr_key(line) for line in sparse_lines):
            problems.append(f"{name} : les deux lectures diffèrent ({match[1]})")
        return fix_ocr(match[1].strip())

    result = {
        "numero": field(r"FACTURE N° (\S+)$", "numero"),
        "fournisseur": field(r"^(.+?) FACTURE N°", "fournisseur"),
        "adresse": field(r"^(.+?) Date :", "adresse"),
        "date": field(r"Date : (\d\d/\d\d/\d{4})$", "date"),
        "client": field(r"^Client : (.+)$", "client"),
    }
    ht = amount(field(r"Total HT\s*: ?([\d ]+,\d\d)", "total_ht"))
    rate = amount(field(r"TVA (\d+(?:,\d+)?) ?%", "taux_tva_pct"))
    tva = amount(field(r"TVA [\d,]+ ?% ?: ?([\d ]+,\d\d)", "tva"))
    ttc = amount(field(r"TTC : ?([\d ]+,\d\d)", "ttc"))

    lines = []
    body = re.search(r"PU ?HT\n(.*?)^[^\n]*Total HT", table_text, re.M | re.S)
    for raw in (body[1].splitlines() if body else []):
        if not raw.strip():
            continue
        match = re.fullmatch(r"(.+?)\s+(\S+) (\d+,\d\d)", raw.strip())
        if not match:
            problems.append(f"ligne d'article non reconnue : {raw}")
            continue
        label, quantity, price = match.groups()
        # La référence vient de la seconde lecture, plus nette ; elle doit être au début du libellé.
        refs = [s for s in sparse_lines if len(ocr_key(s)) > 3 and ocr_key(label).startswith(ocr_key(s))]
        ref = max(refs, key=lambda s: len(ocr_key(s)), default="")
        after_ref = re.match(r"[\W_]*".join(ocr_key(ref)) + r"[\W_]*", label, re.I) if ref else None
        designation = label[after_ref.end():] if after_ref else label
        if not after_ref or ocr_key(designation) not in map(ocr_key, sparse_lines):
            problems.append(f"article : les deux lectures diffèrent ({raw})")
        lines.append({
            "rang": len(lines) + 1,
            "ref": ref.upper() or None,
            "designation": fix_ocr(designation),
            "quantite": int(quantity) if quantity.isdecimal() else None,
            "quantite_lue": quantity,
            "recalculee": False,
            "prix_unitaire_ht": amount(price),
        })
    if not lines:
        problems.append("aucune ligne d'article")

    # Une seule quantité illisible : le total HT la donne sans ambiguïté. Deux ou plus : on ne devine pas.
    unread = [line for line in lines if line["quantite"] is None]
    known_sum = sum((line["quantite"] * line["prix_unitaire_ht"] for line in lines if line not in unread), Decimal(0))
    if len(unread) == 1 and ht is not None and unread[0]["prix_unitaire_ht"]:
        quantity = (ht - known_sum) / unread[0]["prix_unitaire_ht"]
        if quantity > 0 and quantity == int(quantity):
            unread[0].update(quantite=int(quantity), recalculee=True)
            known_sum = ht
            unread = []
    problems += [f"quantité illisible, ligne {line['rang']} : {line['quantite_lue']}" for line in unread]

    # La mention ajoutée à la main est le seul texte situé entre « Total HT » et « TTC », hors TVA.
    between = re.search(r"^Total HT.*?\n(.*?)^TTC", "\n".join(sparse_lines), re.M | re.S)
    if not between:
        problems.append("mention : zone des totaux non reconnue")
    notes = [line for line in (between[1].splitlines() if between else []) if not line.startswith("TVA")]

    return result | {
        "lignes": lines,
        "total_ht": ht,
        "taux_tva_pct": rate,
        "tva": tva,
        "ttc": ttc,
        "mention": fix_ocr(" ".join(notes)) or None,
        "textes_bruts": {"psm_6": table_text, "psm_11": sparse_text},
        "a_verifier": problems + check_totals(known_sum, ht, rate, tva, ttc),
    }


def import_factures() -> dict:
    files = find_files("scan_*.jpg")
    records = []
    for f in files:
        image = f.read_bytes()
        records.append(parse_facture(run_ocr(image, 6), run_ocr(image, 11)) | {"_source": {"fichier": f.name}})
    return with_sources(files, records)


# ---------- Programme principal ----------

def import_all() -> dict[str, dict]:
    return {
        "referentiel": import_referentiel(),
        "suivi_devis": import_sheet("SUIVI DEVIS*.xlsx", "suivi devis 2026 (vrai)"),
        "tarifs_perso": import_sheet("SUIVI DEVIS*.xlsx", "tarifs perso"),
        "planning": import_sheet("planning poses*.xlsx", "planning poses"),
        "compta": import_compta(),
        "devis_pdf": import_devis_pdf(),
        "factures": import_factures(),
        "notes": import_notes(),
    }


def count_records(sources: dict[str, dict]) -> dict[str, int]:
    counts = {}
    for name, content in sources.items():
        data = content["donnees"]
        if isinstance(data, dict):
            counts |= {f"{name}.{part}": len(records) for part, records in data.items()}
        else:
            counts[name] = len(data)
            if name in ("devis_pdf", "factures"):
                counts[f"{name} (lignes)"] = sum(len(record["lignes"]) for record in data)
    return counts


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    sources = import_all()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, content in sources.items():
        text = json.dumps(content, ensure_ascii=False, indent=2, default=float)
        (OUTPUT_DIR / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")

    errors = 0
    for name, count in count_records(sources).items():
        expected = EXPECTED_COUNTS[name]
        errors += count != expected
        print(f"{'OK   ' if count == expected else 'ÉCART'} {name} : {count} lus, {expected} attendus")
    for name in ("devis_pdf", "factures"):
        for record in sources[name]["donnees"]:
            errors += len(record["a_verifier"])
            for problem in record["a_verifier"]:
                print(f"À VÉRIFIER {record['_source']['fichier']} : {problem}")
            if record.get("ecart_ttc"):
                print(f"INFO  devis {record['numero']} : TTC écrit {record['ttc']}, "
                      f"mais HT + TVA = {record['total_ht'] + record['tva']}")
            for line in record["lignes"]:
                if line.get("recalculee"):
                    print(f"INFO  facture {record['numero']}, ligne {line['rang']} : quantité lue "
                          f"« {line['quantite_lue']} », recalculée {line['quantite']} avec le total HT")
    print(f"{len(sources)} fichiers écrits dans {OUTPUT_DIR}")
    if errors:
        print(f"{errors} problème(s) à régler avant d'utiliser ces données.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
