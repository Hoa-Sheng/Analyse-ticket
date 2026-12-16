"""Tests de l'import. Usage : python -m unittest discover -s ingestion -v

Les valeurs attendues des factures et des devis ont été transcrites à l'œil depuis
les images et les PDF du pack, dont toutes les données sont fictives.
"""
import json
import shutil
import unittest
from decimal import Decimal

import import_sources as imp

# numero: (fournisseur, date, [(ref, designation, quantite, prix unitaire)], total HT, TVA, TTC, mention)
FACTURES = {
    "FA4288": ("KPRO Menuiseries", "27/01/2026", [
        ("FENPVC2V", "Fenêtre PVC 2 vantaux", 6, "394.97"),
        ("PF PVC", "Porte-fenêtre PVC", 6, "587.50"),
        ("FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 7, "496.70"),
    ], "9371.72", "1874.34", "11246.06", None),
    "FA5369": ("MENUIZ'OUEST", "27/04/2026", [
        ("FEN-ALU-1V", "Fenêtre alu 1 vantail", 2, "367.68"),
        ("PF-PVC", "Porte-fenêtre PVC", 8, "567.58"),
        ("VR-ELEC", "Volet roulant électrique", 6, "312.76"),
        ("FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 4, "492.49"),
        ("VB-BOIS", "Volet battant bois", 3, "231.89"),
    ], "9818.19", "1963.64", "11781.83", "voir avoir"),
    "FA9615": ("FENÊTRALU SAS", "26/09/2026", [
        ("FEN BOIS 2V", "Fenêtre bois 2 vantaux", 1, "475.95"),
        ("VBBOIS", "Volet battant bois", 8, "215.69"),
        ("PFPVC", "Porte-fenêtre PVC", 6, "572.65"),
    ], "5637.37", "1127.47", "6764.84", "voir avoir"),
    "F-1123": ("MENUIZ'OUEST", "22/02/2026", [
        ("BAIE ALU 240", "Baie coulissante alu 240", 8, "1548.72"),
        ("FEN BOIS 2V", "Fenêtre bois 2 vantaux", 1, "499.47"),
        ("PF PVC", "Porte-fenêtre PVC", 4, "598.80"),
    ], "15284.43", "3056.89", "18341.32", None),
    "F-9694": ("MENUIZ'OUEST", "17/03/2026", [
        ("FEN PVC 2V", "Fenêtre PVC 2 vantaux", 6, "379.79"),
        ("BAIE ALU 240", "Baie coulissante alu 240", 3, "1502.35"),
    ], "6785.79", "1357.16", "8142.95", "PAYÉ"),
    "2026/5758": ("KPRO Menuiseries", "01/09/2026", [
        ("FEN-PVC-2V", "Fenêtre PVC 2 vantaux", 4, "364.91"),
        ("PF-PVC", "Porte-fenêtre PVC", 7, "600.02"),
        ("VB-BOIS", "Volet battant bois", 7, "236.76"),
    ], "7317.10", "1463.42", "8780.52", "payé chq 12/03"),
}
ADRESSES = {
    "KPRO Menuiseries": "ZI des Landes, 49 (fictif)",
    "MENUIZ'OUEST": "Rue du Port, 44 (fictif)",
    "FENÊTRALU SAS": "Parc d'activités, 72 (fictif)",
}

# numero: (client, ville, [(texte, montant)], total HT, taux, TVA, TTC, attestation)
DEVIS = {
    "D2026-099": ("Mme Bertrand-Lemoine", "Beaucouzé", [
        ("2 x Volet battant bois", "760"), ("3 x Volet roulant électrique", "1485"),
        ("6 x Fenêtre alu 1 vantail", "3240"), ("4 x Porte d'entrée alu", "8600"), ("Pose et dépose", "780"),
    ], "14865.00", "5.5", "817.58", "15682.57", "NON FOURNIE"),
    "D2026-018": ("Mairie de Saint-Sylvain", "Avrillé", [
        ("3 x Porte-fenêtre PVC", "2670"), ("Pose et dépose", "780"),
    ], "3450.00", "10", "345.00", "3795.00", None),
    "D98": ("M. Le Goff", "Montreuil-Juigné", [
        ("2 x Fenêtre alu 1 vantail", "1080"), ("5 x Fenêtre bois 2 vantaux", "3900"),
        ("4 x Volet roulant électrique", "1980"), ("Pose et dépose", "780"),
    ], "7740.00", "5.5", "425.70", "8165.70", "NON FOURNIE"),
    "DV90": ("Mme Nguyen", "Brissac", [
        ("1 x Fenêtre bois 2 vantaux", "780"), ("6 x Fenêtre PVC 2 vantaux", "3672"),
        ("3 x Porte-fenêtre PVC", "2670"), ("Pose et dépose", "1200"),
    ], "8322.00", "10", "832.20", "9154.20", None),
    "DV31": ("M. Rouxel", "Avrillé", [
        ("1 x Porte d'entrée alu", "2150"), ("5 x Fenêtre bois 2 vantaux", "3900"),
        ("4 x Baie coulissante alu 240", "9520"), ("3 x Volet roulant électrique", "1485"), ("Pose incluse ?", None),
    ], "17055.00", "10", "1705.50", "18760.50", None),
}

TABLE_TEXT = """KPRO Menuiseries FACTURE N° FA1
Zi des Landes, 49 (fictif) Date : 01/02/2026
Client : ATELIERS MICHEL (fictif) - Angers
Réf. Désignation Qté PU HT
PF-PVC Porte-fenétre PVC 2 100,00
VB-BOIS Volet battant bois 3 50,00
Total HT : 350,00 €
TVA 20 % : 70,00 €
TTC : 420,00 €
"""
SPARSE_TEXT = """KPRO Menuiseries
FACTURE N° FA1
Zi des Landes, 49 (fictif)
Date : 01/02/2026
Client : ATELIERS MICHEL (fictif) - Angers
PF-PVC
Porte-fenétre PVC
VB-BOIS
Volet battant bois
Total HT : 350,00 €
TVA 20 % : 70,00 €
TTC : 420,00 €
"""


class ParseFactureTest(unittest.TestCase):
    """Textes inventés : une lecture douteuse est signalée, jamais devinée."""

    def test_clean_text_has_no_problem(self) -> None:
        self.assertEqual(imp.parse_facture(TABLE_TEXT, SPARSE_TEXT)["a_verifier"], [])

    def test_one_unreadable_quantity_is_computed_and_marked(self) -> None:
        facture = imp.parse_facture(TABLE_TEXT.replace("bois 3 50", "bois ?? 50"), SPARSE_TEXT)
        line = facture["lignes"][1]
        self.assertEqual((line["quantite"], line["quantite_lue"], line["recalculee"]), (3, "??", True))
        self.assertEqual(facture["a_verifier"], [])

    def test_two_unreadable_quantities_are_not_guessed(self) -> None:
        text = TABLE_TEXT.replace("bois 3 50", "bois ?? 50").replace("PVC 2 100", "PVC Z 100")
        facture = imp.parse_facture(text, SPARSE_TEXT)
        self.assertEqual([line["quantite"] for line in facture["lignes"]], [None, None])
        self.assertTrue(facture["a_verifier"])

    def test_misread_values_are_reported(self) -> None:
        for wrong in (("3 50,00", "8 50,00"), ("3 50,00", "3 56,00"), ("350,00", "850,00"), ("70,00", "76,00"),
                      ("420,00", "426,00"), ("FA1", "FA7"), ("01/02/2026", "07/02/2026"), ("VB-BOIS", "VR-BOIS"),
                      ("battant", "baitant"), ("VB-BOIS Volet battant bois 3 50,00\n", "")):
            with self.subTest(wrong):
                self.assertTrue(imp.parse_facture(TABLE_TEXT.replace(*wrong), SPARSE_TEXT)["a_verifier"])

    def test_blank_scan_is_reported(self) -> None:
        self.assertTrue(imp.parse_facture("", "")["a_verifier"])


@unittest.skipUnless(any(imp.INPUT_DIR.rglob("scan_*.jpg")) and shutil.which("tesseract"),
                     "il faut le pack dans data/input_data/ et Tesseract dans le PATH")
class ImportPackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sources = imp.import_all()

    def data(self, name: str) -> list | dict:
        return self.sources[name]["donnees"]

    def test_expected_counts(self) -> None:
        self.assertEqual(imp.count_records(self.sources), imp.EXPECTED_COUNTS)

    def test_referentiel_matches_ontology(self) -> None:
        produits, regles = self.data("referentiel")["produits"], self.data("referentiel")["regles"]
        distinct = [len({p[k] for p in produits}) for k in ("Ref_Produit", "Categorie", "Fournisseur",
                                                            "Source_Catalogue")]
        self.assertEqual(distinct, [14, 7, 6, 10])
        self.assertEqual(len({r["Source_Reglementaire"] for r in regles}), 9)

    def test_suivi_keeps_raw_values(self) -> None:
        suivi = self.data("suivi_devis")
        self.assertEqual(len({row["client"] for row in suivi}), 17)
        self.assertEqual(len({row["statut"] for row in suivi} - {None}), 8)
        self.assertEqual({row["TVA?"] for row in suivi}, {"5,5 RGE", "5,5", "5.5%", "10", "10%", "20", "?", None})
        remarks = [row["remarque"] for row in suivi]
        self.assertEqual((remarks.count("DOUBLON"), remarks.count("doublon ?")), (3, 15))
        # Cellule date d'Excel convertie (46354), texte de Bruno laissé tel quel.
        self.assertEqual([suivi[0]["date"], suivi[1]["date"]], ["2026-11-28", "11/10"])
        self.assertEqual([suivi[0]["montant"], suivi[1]["montant"], suivi[2]["montant"]], [7920, "2910", "8 330€"])

    def test_compta_is_lossless(self) -> None:
        [path] = imp.find_files("export_compta*.csv")
        original = path.read_bytes().decode("latin-1").splitlines()[2:]
        rebuilt = [";".join(v for k, v in row.items() if k != "_source") for row in self.data("compta")]
        self.assertEqual(rebuilt, original)

    def test_factures_match_images(self) -> None:
        factures = {f["numero"]: f for f in self.data("factures")}
        self.assertEqual(factures.keys(), FACTURES.keys())
        for numero, (fournisseur, date, lines, ht, tva, ttc, mention) in FACTURES.items():
            with self.subTest(numero):
                f = factures[numero]
                self.assertEqual(f["a_verifier"], [])
                self.assertEqual((f["fournisseur"], f["adresse"], f["date"], f["client"], f["mention"]),
                                 (fournisseur, ADRESSES[fournisseur], date, "ATELIERS MICHEL (fictif) · Angers",
                                  mention))
                self.assertEqual([(r["ref"], r["designation"], r["quantite"], r["prix_unitaire_ht"])
                                  for r in f["lignes"]], [(a, b, c, Decimal(d)) for a, b, c, d in lines])
                self.assertEqual((f["total_ht"], f["taux_tva_pct"], f["tva"], f["ttc"]),
                                 (Decimal(ht), 20, Decimal(tva), Decimal(ttc)))
        computed = [(n, r["rang"]) for n, f in factures.items() for r in f["lignes"] if r["recalculee"]]
        self.assertEqual(computed, [("2026/5758", 2)])

    def test_devis_match_pdf(self) -> None:
        devis = {d["numero"]: d for d in self.data("devis_pdf")}
        self.assertEqual(devis.keys(), DEVIS.keys())
        for numero, (client, ville, lines, ht, rate, tva, ttc, attestation) in DEVIS.items():
            with self.subTest(numero):
                d = devis[numero]
                self.assertEqual(d["a_verifier"], [])
                self.assertEqual((d["client"], d["ville"], d["attestation_tva"]), (client, ville, attestation))
                self.assertEqual([(r["texte"], r["montant_ht"]) for r in d["lignes"]],
                                 [(text, Decimal(value) if value else None) for text, value in lines])
                self.assertEqual((d["total_ht"], d["taux_tva_pct"], d["tva"], d["ttc"]),
                                 tuple(map(Decimal, (ht, rate, tva, ttc))))
        self.assertEqual({n: d["ecart_ttc"] for n, d in devis.items() if d["ecart_ttc"]},
                         {"D2026-099": Decimal("-0.01")})

    def test_feuil3_is_never_imported(self) -> None:
        self.assertNotIn("Feuil3", json.dumps(self.sources, ensure_ascii=False, default=float))

    def test_import_is_repeatable(self) -> None:
        self.assertEqual(imp.import_all(), self.sources)


if __name__ == "__main__":
    unittest.main()
