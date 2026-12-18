"""Tests de l'import sans le pack de Bruno ni Tesseract. Usage : python -m unittest discover -s ingestion -v

Les fichiers sont fabriqués dans un dossier temporaire, avec des données inventées.
"""
import base64
import contextlib
import hashlib
import io
import json
import subprocess
import tempfile
import unittest
import zipfile
import zlib
from decimal import Decimal
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

import import_sources as imp
from test_import_sources import SPARSE_TEXT, TABLE_TEXT

XMLNS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
UNREADABLE_SHEET = "<ceci n'est pas du XML"


# ---------- Fabrication des faux fichiers ----------

def sheet_xml(*rows: list, first: int = 1) -> str:
    """Une liste par ligne : texte, nombre ou None. Une cellule déjà en XML est gardée telle quelle."""
    xml = ""
    for number, row in enumerate(rows, start=first):
        cells = ""
        for column, value in zip("ABCDEFGH", row):
            ref = f'r="{column}{number}"'
            if isinstance(value, str) and value.startswith("<c "):
                cells += value.replace("<c ", f"<c {ref} ", 1)
            elif isinstance(value, str):
                cells += f'<c {ref} t="inlineStr"><is><t>{escape(value)}</t></is></c>'
            elif value is not None:
                cells += f"<c {ref}><v>{value}</v></c>"
        xml += f'<row r="{number}">{cells}</row>'
    return f"<worksheet {XMLNS}><sheetData>{xml}</sheetData></worksheet>"


def write_xlsx(path: Path, sheets: dict[str, str]) -> None:
    names = "".join(f'<sheet name="{name}" r:id="r{i}"/>' for i, name in enumerate(sheets))
    links = "".join(f'<Relationship Id="r{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(len(sheets)))
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("xl/workbook.xml", f'<workbook {XMLNS} xmlns:r="{REL_NS}"><sheets>{names}</sheets></workbook>')
        book.writestr("xl/_rels/workbook.xml.rels", f"<Relationships>{links}</Relationships>")
        # Style 0 : nombre ordinaire. Style 1 : date personnalisée. Style 2 : date standard d'Excel.
        book.writestr("xl/styles.xml", f'<styleSheet {XMLNS}><numFmts><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/>'
                                       '</numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="164"/><xf numFmtId="14"/>'
                                       "</cellXfs></styleSheet>")
        book.writestr("xl/sharedStrings.xml", f"<sst {XMLNS}><si><t>simple</t></si>"
                                              "<si><r><t>en deux </t></r><r><t>morceaux</t></r></si></sst>")
        for i, content in enumerate(sheets.values()):
            book.writestr(f"xl/worksheets/sheet{i}.xml", content)


def make_pdf(texts: list[tuple[int, int, str]]) -> bytes:
    body = "".join(f"BT 1 0 0 1 {x} {y} Tm ({text}) Tj T* ET\n" for x, y, text in texts).encode("latin-1")
    return b"%PDF-1.4\nstream\n" + base64.a85encode(zlib.compress(body)) + b"~>endstream\n"


def devis_pdf(price: str = "100.00 €", pose: str = "50.00 €", ht: str = "150.00 €", tva: str = "15.00 €",
              ttc: str = "165.00 €", label: str = "2 x Volet test") -> bytes:
    def encoded(text: str) -> str:
        return text.replace("€", r"\200").replace("°", r"\260")  # codes octaux, comme ReportLab

    return make_pdf([(x, y, encoded(text)) for x, y, text in [
        (300, 580, f"TVA 10% {tva}"), (300, 560, f"TTC {ttc}"), (300, 600, f"Total HT {ht}"),
        (400, 700, price), (50, 700, label), (400, 680, pose), (50, 680, "Pose et dépose"),
        (50, 800, "ATELIERS MICHEL"), (50, 780, "DEVIS n° D-TEST"), (50, 760, "Client : Mme Test"), (50, 745, "Angers"),
    ]])


def parse_pdf(data: bytes) -> dict:
    return imp.parse_devis(imp.read_pdf_texts(data))


class TempDirTest(unittest.TestCase):
    """Remplace data/input_data/ et data/extracted/ par des dossiers temporaires."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.input, self.output = Path(folder.name) / "input", Path(folder.name) / "output"
        self.input.mkdir()
        for name, path in (("INPUT_DIR", self.input), ("OUTPUT_DIR", self.output)):
            patcher = mock.patch.object(imp, name, path)
            patcher.start()
            self.addCleanup(patcher.stop)


# ---------- Excel, CSV et notes ----------

class ReadSheetTest(TempDirTest):
    def read(self, content: str, header_row: int = 1) -> list[dict]:
        path = self.input / "test.xlsx"
        write_xlsx(path, {"Données": content, "Feuil3": UNREADABLE_SHEET})
        return imp.read_sheet(path, "Données", header_row)

    def test_each_kind_of_cell(self) -> None:
        for cell, expected in (
            ("texte écrit dans la cellule", "texte écrit dans la cellule"),
            ('<c t="s"><v>0</v></c>', "simple"),
            ('<c t="s"><v>1</v></c>', "en deux morceaux"),
            (12, 12),
            (12.5, 12.5),
            ("8 330€", "8 330€"),
            ('<c s="1"><v>46354</v></c>', "2026-11-28"),
            ('<c s="2"><v>46354.75</v></c>', "2026-11-28"),
            (46354, 46354),  # même nombre sans style de date : ce n'est pas une date
            ('<c t="str"><f>A1</f><v>résultat</v></c>', "résultat"),
            ('<c t="e"><v>#N/A</v></c>', "#N/A"),
            ("<c />", None),
        ):
            with self.subTest(cell):
                [record] = self.read(sheet_xml(["réf", "valeur"], ["x", cell]))
                self.assertEqual(record["valeur"], expected)

    def test_empty_rows_are_skipped_and_line_numbers_kept(self) -> None:
        records = self.read(sheet_xml(["avertissement"], ["réf", "valeur"], ["a", 1], [], ["b", None]), header_row=2)
        self.assertEqual([(r["réf"], r["valeur"], r["_source"]["ligne"]) for r in records], [("a", 1, 3), ("b", None, 5)])
        self.assertEqual(records[0]["_source"], {"fichier": "test.xlsx", "feuille": "Données", "ligne": 3})

    def test_value_without_title_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, r"test\.xlsx, Données, ligne 2 : colonnes sans titre \['B'\]"):
            self.read(sheet_xml(["réf"], ["a", "perdu ?"]))


class FilesTest(TempDirTest):
    def test_files_are_found_in_any_subfolder(self) -> None:
        for folder in ("b", "a/pack"):
            (self.input / folder).mkdir(parents=True)
            (self.input / folder / "note_1.txt").write_text("x", encoding="utf-8")
        self.assertEqual(imp.find_files("note_*.txt"),
                         [self.input / "a/pack/note_1.txt", self.input / "b/note_1.txt"])

    def test_missing_file_is_an_error(self) -> None:
        with self.assertRaisesRegex(FileNotFoundError, "note_"):
            imp.find_files("note_*.txt")

    def test_notes_keep_full_text_and_fingerprint(self) -> None:
        content = "Porte 3e étage\r\n  SANS ascenseur\n".encode()
        (self.input / "note_1.txt").write_bytes(content)
        self.assertEqual(imp.import_notes(), {
            "sources": [{"fichier": "note_1.txt", "sha256": hashlib.sha256(content).hexdigest()}],
            "donnees": [{"texte": content.decode(), "_source": {"fichier": "note_1.txt"}}],
        })

    def test_compta(self) -> None:
        path = self.input / "export_compta_test.csv"
        path.write_bytes('avertissement\ndate;libellé;débit\n01/02;"Forêt ; bois";12,50\n02/02;;\n'.encode("latin-1"))
        self.assertEqual(imp.import_compta()["donnees"], [
            {"date": "01/02", "libellé": "Forêt ; bois", "débit": "12,50", "_source": {"fichier": path.name, "ligne": 3}},
            {"date": "02/02", "libellé": "", "débit": "", "_source": {"fichier": path.name, "ligne": 4}},
        ])

    def test_compta_row_with_extra_column_is_an_error(self) -> None:
        (self.input / "export_compta_test.csv").write_bytes(b"avertissement\ndate;debit\n01/02;12;perdu ?\n")
        with self.assertRaises(ValueError):
            imp.import_compta()


# ---------- Montants et totaux ----------

class AmountTest(unittest.TestCase):
    def test_readable_amounts(self) -> None:
        for text, expected in (("1 485.00 €", "1485.00"), ("1548,72", "1548.72"), ("1 470,00 €", "1470.00"),
                               ("760", "760"), ("-350.00 €", "-350.00"), ("- 350,00", "-350.00")):
            with self.subTest(text):
                self.assertEqual(imp.amount(text), Decimal(expected))

    def test_no_amount_or_unexpected_format_is_never_guessed(self) -> None:
        for text in (None, "", "-", "?", "Pose incluse ?", "1.485,00 €", "1,485.00", "(350.00)", "350-", "−350"):
            with self.subTest(text):
                self.assertIsNone(imp.amount(text))


class CheckTotalsTest(unittest.TestCase):
    def check(self, lines: str, ht: str, tva: str, ttc: str, gap: str = "0") -> int:
        return len(imp.check_totals(Decimal(lines), Decimal(ht), Decimal("5.5"), Decimal(tva), Decimal(ttc), Decimal(gap)))

    def test_number_of_problems(self) -> None:
        self.assertEqual(self.check("100", "100", "5.50", "105.50"), 0)
        self.assertEqual(self.check("90", "100", "5.50", "105.50"), 1)   # somme des lignes
        self.assertEqual(self.check("100", "100", "5.60", "105.60"), 1)  # TVA
        self.assertEqual(self.check("100", "100", "5.50", "105.60"), 1)  # TTC
        self.assertEqual(self.check("90", "100", "6.00", "105.50"), 3)

    def test_one_cent_gap_is_accepted_only_on_demand(self) -> None:
        self.assertEqual(self.check("100", "100", "5.50", "105.49"), 1)
        self.assertEqual(self.check("100", "100", "5.50", "105.49", gap="0.01"), 0)
        self.assertEqual(self.check("100", "100", "5.50", "105.48", gap="0.01"), 1)

    def test_missing_total_is_reported(self) -> None:
        for missing in range(1, 5):
            values = [Decimal(0)] * 5
            values[missing] = None
            with self.subTest(missing):
                self.assertEqual(imp.check_totals(*values), ["total HT, TVA ou TTC illisible"])


# ---------- Devis PDF ----------

class DevisPdfTest(unittest.TestCase):
    def test_correct_quote(self) -> None:
        devis = parse_pdf(devis_pdf())
        self.assertEqual(devis["a_verifier"], [])
        self.assertEqual((devis["numero"], devis["entete"], devis["client"], devis["ville"], devis["attestation_tva"]),
                         ("D-TEST", "ATELIERS MICHEL", "Mme Test", "Angers", None))
        # Le PDF donne les textes dans le désordre : c'est leur hauteur qui associe libellé et montant.
        self.assertEqual([(r["rang"], r["type_ligne"], r["quantite"], r["designation"], r["montant_ht"])
                          for r in devis["lignes"]],
                         [(1, "ouvrage", 2, "Volet test", 100), (2, "pose", None, "Pose et dépose", 50)])
        self.assertEqual((devis["total_ht"], devis["taux_tva_pct"], devis["tva"], devis["ttc"], devis["ecart_ttc"]),
                         (150, 10, 15, 165, 0))

    def test_credit_note_stays_negative(self) -> None:
        devis = parse_pdf(devis_pdf("-100.00 €", "-50.00 €", "-150.00 €", "-15.00 €", "-165.00 €"))
        self.assertEqual([r["montant_ht"] for r in devis["lignes"]], [-100, -50])
        self.assertEqual((devis["total_ht"], devis["tva"], devis["ttc"]), (-150, -15, -165))
        self.assertEqual(devis["a_verifier"], [])

    def test_doubtful_quotes_are_reported(self) -> None:
        for change in ({"price": "?"}, {"price": "1.100,00 €"}, {"ht": "1.150,00 €"}, {"ht": "160.00 €"},
                       {"tva": "16.00 €"}, {"ttc": "166.00 €"}, {"label": "Volet sans quantité"}):
            with self.subTest(change):
                self.assertTrue(parse_pdf(devis_pdf(**change))["a_verifier"])

    def test_unknown_layout_is_reported(self) -> None:
        devis = parse_pdf(make_pdf([(50, 800, "Autre document")]))
        self.assertEqual((devis["lignes"], devis["textes_bruts"]), ([], ["Autre document"]))
        self.assertEqual(devis["a_verifier"], ["mise en page non reconnue"])

    def test_escaped_characters(self) -> None:
        data = make_pdf([(50, 10, r"Volet \(bois\) \351tanche 5 \200")])
        self.assertEqual(imp.read_pdf_texts(data), [(50.0, 10.0, "Volet (bois) étanche 5 €")])


# ---------- Factures scannées ----------

class FactureTest(unittest.TestCase):
    def test_values_of_a_clean_invoice(self) -> None:
        facture = imp.parse_facture(TABLE_TEXT, SPARSE_TEXT)
        self.assertEqual((facture["numero"], facture["fournisseur"], facture["adresse"], facture["date"]),
                         ("FA1", "KPRO Menuiseries", "ZI des Landes, 49 (fictif)", "01/02/2026"))
        self.assertEqual([(r["ref"], r["designation"], r["quantite"], r["prix_unitaire_ht"]) for r in facture["lignes"]],
                         [("PF-PVC", "Porte-fenêtre PVC", 2, 100), ("VB-BOIS", "Volet battant bois", 3, 50)])
        self.assertIsNone(facture["mention"])

    def test_handwritten_note(self) -> None:
        facture = imp.parse_facture(TABLE_TEXT, SPARSE_TEXT.replace("TTC :", "PAYE\nTTC :"))
        self.assertEqual((facture["mention"], facture["a_verifier"]), ("PAYÉ", []))

    def test_blank_line_is_harmless_but_unknown_line_is_reported(self) -> None:
        blank = imp.parse_facture(TABLE_TEXT.replace("VB-BOIS", "\nVB-BOIS"), SPARSE_TEXT)
        self.assertEqual((len(blank["lignes"]), blank["a_verifier"]), (2, []))
        unknown = imp.parse_facture(TABLE_TEXT.replace("VB-BOIS", "tache\nVB-BOIS"), SPARSE_TEXT)
        self.assertEqual(unknown["a_verifier"], ["ligne d'article non reconnue : tache"])

    def test_unreadable_quantity_with_free_item_is_not_guessed(self) -> None:
        facture = imp.parse_facture(TABLE_TEXT.replace("bois 3 50,00", "bois ?? 0,00"), SPARSE_TEXT)
        self.assertEqual((facture["lignes"][1]["quantite"], facture["lignes"][1]["recalculee"]), (None, False))
        self.assertIn("quantité illisible, ligne 2 : ??", facture["a_verifier"])


class RunOcrTest(unittest.TestCase):
    def test_image_goes_through_stdin(self) -> None:
        done = subprocess.CompletedProcess([], 0, stdout="Réf\r\nTTC\f".encode())
        with mock.patch.object(imp.subprocess, "run", return_value=done) as run:
            self.assertEqual(imp.run_ocr(b"image", 6), "Réf\nTTC")
        self.assertEqual(run.call_args.kwargs["input"], b"image")
        self.assertEqual(run.call_args.args[0], ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"])

    def test_missing_tesseract_gives_a_clear_message(self) -> None:
        with mock.patch.object(imp.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(SystemExit, "Tesseract est introuvable"):
                imp.run_ocr(b"image", 6)


# ---------- Programme complet, sur un faux pack ----------

class MainTest(TempDirTest):
    COUNTS = dict.fromkeys(imp.EXPECTED_COUNTS, 1) | {"devis_pdf (lignes)": 2, "factures (lignes)": 2}

    def setUp(self) -> None:
        super().setUp()
        table = sheet_xml(["avertissement"], ["réf", "valeur"], ["a", 1])
        write_xlsx(self.input / "2-Referentiels-test.xlsx", dict.fromkeys(
            ("Grille_Tarifs_Fournisseurs", "Regles_RGE_2026", "Accords_Fournisseurs"), sheet_xml(["réf"], ["a"])))
        # « Feuil3 » est illisible exprès : l'ouvrir ferait échouer l'import.
        write_xlsx(self.input / "SUIVI DEVIS test.xlsx",
                   {"suivi devis 2026 (vrai)": table, "tarifs perso": table, "Feuil3": UNREADABLE_SHEET})
        write_xlsx(self.input / "planning poses test.xlsx", {"planning poses": table})
        (self.input / "export_compta_test.csv").write_bytes(b"avertissement\ndate;debit\n01/02;12\n")
        (self.input / "note_test.txt").write_bytes("Porte abîmée".encode())
        (self.input / "devis_test.pdf").write_bytes(devis_pdf())
        (self.input / "scan_test.jpg").write_bytes(b"image")

    def run_main(self, table_text: str = TABLE_TEXT) -> tuple[int, str]:
        stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with (mock.patch.object(imp, "EXPECTED_COUNTS", self.COUNTS),
              mock.patch.object(imp, "run_ocr", side_effect=lambda image, mode: {6: table_text, 11: SPARSE_TEXT}[mode]),
              contextlib.redirect_stdout(stdout)):
            code = imp.main()
        stdout.seek(0)
        return code, stdout.read()

    def test_every_source_is_written(self) -> None:
        code, printed = self.run_main()
        self.assertEqual(code, 0, printed)
        self.assertEqual(sorted(f.stem for f in self.output.iterdir()),
                         ["compta", "devis_pdf", "factures", "notes", "planning", "referentiel", "suivi_devis", "tarifs_perso"])
        notes = json.loads((self.output / "notes.json").read_text(encoding="utf-8"))
        self.assertEqual(notes["donnees"][0]["texte"], "Porte abîmée")
        devis = json.loads((self.output / "devis_pdf.json").read_text(encoding="utf-8"))
        self.assertEqual(devis["donnees"][0]["ttc"], 165.0)

    def test_missing_row_gives_an_error_code(self) -> None:
        (self.input / "export_compta_test.csv").write_bytes(b"avertissement\ndate;debit\n")
        code, printed = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("ÉCART compta : 0 lus, 1 attendus", printed)

    def test_doubtful_value_gives_an_error_code(self) -> None:
        (self.input / "devis_test.pdf").write_bytes(devis_pdf(ht="160.00 €"))
        code, printed = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("À VÉRIFIER devis_test.pdf : somme des lignes", printed)

    def test_computed_quantity_and_one_cent_gap_are_only_information(self) -> None:
        (self.input / "devis_test.pdf").write_bytes(devis_pdf(ttc="164.99 €"))
        code, printed = self.run_main(TABLE_TEXT.replace("bois 3 50", "bois ?? 50"))
        self.assertEqual(code, 0, printed)
        self.assertIn("INFO  devis D-TEST : TTC écrit 164.99, mais HT + TVA = 165.00", printed)
        self.assertIn("INFO  facture FA1, ligne 2 : quantité lue « ?? », recalculée 3", printed)


if __name__ == "__main__":
    unittest.main()
