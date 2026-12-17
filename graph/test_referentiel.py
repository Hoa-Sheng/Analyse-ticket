"""Tests de la construction du graphe. Usage : python -m unittest discover -s graph -v

Ils lisent data/extracted/referentiel.json (produit par python ingestion/import_sources.py),
et sont ignorés si ce fichier n'existe pas. Aucune base Neo4j n'est nécessaire.
Valeurs attendues : graph/ontologie.md §1 à §3, toutes les données du pack sont fictives.
"""
import unittest

import referentiel as ref


class Conversions(unittest.TestCase):
    def test_nombres_du_classeur(self):
        self.assertEqual(ref.number("1 470,00 €"), 1470.0)
        self.assertEqual(ref.number("1 470,00 €"), 1470.0)
        self.assertEqual(ref.number("2,5 h"), 2.5)
        self.assertEqual(ref.number("5,5%"), 5.5)
        self.assertIsNone(ref.number(""))

    def test_seuils(self):
        self.assertEqual(ref.threshold("<= 1.30 W/m²K"), ("Uw", "<=", 1.3))
        self.assertEqual(ref.threshold("Ud <= 1.40 W/m²K"), ("Ud", "<=", 1.4))
        self.assertEqual(ref.threshold("Delta R > 0.22 m²K/W"), ("DeltaR", ">", 0.22))
        self.assertIsNone(ref.threshold("Non requis"))
        self.assertEqual(ref.sw_threshold("... Uw <= 1.30 W/m²K et Sw >= 0.3"), (">=", 0.3))

    def test_dimensions(self):
        self.assertEqual(ref.dimensions("215 x 90 cm"), (215.0, 90.0))
        with self.assertRaises(ValueError):
            ref.dimensions("215 cm")


@unittest.skipUnless(ref.SOURCE.exists(), "lancer d'abord python ingestion/import_sources.py")
class GrapheDuReferentiel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = ref.load()
        cls.by_key = {label: {row[ref.KEYS[label]]: row for row in rows} for label, rows in cls.g.nodes.items()}
        cls.evaluations = {(e.start[1], e.end[1]): e.props for e in cls.g.edges if e.type == "EVALUE_POUR"}

    def test_comptages_de_l_ontologie(self):
        self.assertEqual(ref.check_counts(self.g), [])
        self.assertEqual(sum(self.g.node_counts().values()), 68)
        self.assertEqual(len(self.g.edges), 124)

    def test_cles_uniques(self):
        for label, rows in self.g.nodes.items():
            keys = [row[ref.KEYS[label]] for row in rows]
            self.assertEqual(len(keys), len(set(keys)), label)

    def test_aretes_vers_des_noeuds_existants(self):
        for e in self.g.edges:
            self.assertIn(e.start[1], self.by_key[e.start[0]], e)
            self.assertIn(e.end[1], self.by_key[e.end[0]], e)

    def test_produit_converti(self):
        p = self.by_key["Produit"]["KL-BAIE-ALU-02"]
        self.assertEqual((p["prix_achat_ht"], p["coefficient_marge"], p["prix_vente_base_ht"]), (980.0, 1.5, 1470.0))
        self.assertEqual((p["temps_pose_h"], p["taux_horaire_pose_ht"]), (4.5, 55.0))
        self.assertEqual((p["mesure_thermique"], p["type_mesure"]), (1.4, "Uw"))
        self.assertEqual((p["feuille"], p["ligne"]), ("Grille_Tarifs_Fournisseurs", 3))

    def test_prix_de_vente_egal_achat_fois_coefficient(self):
        for p in self.g.nodes["Produit"]:
            self.assertAlmostEqual(p["prix_achat_ht"] * p["coefficient_marge"], p["prix_vente_base_ht"], places=2, msg=p["ref"])

    def test_grandeur_thermique_par_famille(self):
        produits = self.by_key["Produit"]
        self.assertEqual(produits["KL-PORTE-ALU-03"]["type_mesure"], "Ud")
        self.assertEqual(produits["VR-SOLAIRE-BUB-08"]["type_mesure"], "DeltaR")
        self.assertIsNone(produits["AGENC-DRESSING-10"]["mesure_thermique"])

    def test_evaluations(self):
        statuts = [p["statut"] for p in self.evaluations.values()]
        self.assertEqual((statuts.count("conforme"), statuts.count("indetermine"), statuts.count("non_conforme")), (5, 6, 1))
        limite = sorted(k[0] for k, p in self.evaluations.items() if p["a_la_limite"])
        self.assertEqual(limite, ["BOIS-FEN-CHENE-06", "KL-BAIE-ALU-02", "KL-BAIE-GALAND-14", "KL-FEN-ALU-01"])

    def test_volet_au_seuil_strict(self):
        e = self.evaluations[("VR-SOLAIRE-BUB-08", "RGE-VOLET-04")]
        self.assertEqual((e["statut"], e["mesure"], e["seuil"], e["a_la_limite"]), ("non_conforme", 0.22, 0.22, None))

    def test_fenetres_sans_sw(self):
        e = self.evaluations[("PVC-FEN-CONF-04", "RGE-FEN-01")]
        self.assertEqual(e["statut"], "indetermine")
        self.assertIsNone(self.by_key["Produit"]["PVC-FEN-CONF-04"]["sw"])

    def test_regles(self):
        r = self.by_key["Regle"]
        self.assertEqual({c: r[c]["priorite"] for c in ("TVA-NEUF-AGENC-06", "RGE-FEN-01", "TVA-RENO-STD-05")},
                         {"TVA-NEUF-AGENC-06": 1, "RGE-FEN-01": 2, "TVA-RENO-STD-05": 3})
        self.assertEqual((r["RGE-FEN-01"]["seuil_sw"], r["RGE-FEN-01"]["operateur_sw"]), (0.3, ">="))
        maj = r["MAJ-CHNT-DEPOSE-07"]
        self.assertEqual((maj["taux_tva_pct"], maj["taux_tva_source_pct"], maj["majoration_temps_pose_pct"]), (None, 5.5, 25.0))
        self.assertEqual(r["TVA-NEUF-AGENC-06"]["logique_conditions"], "OU")

    def test_usage_habitation(self):
        exige = {(e.start[1], e.end[1]) for e in self.g.edges if e.type == "EXIGE"}
        avec = sorted(code for code, cond in exige if cond == "usage_habitation")
        self.assertEqual(avec, ["RGE-BAIE-02", "RGE-FEN-01", "RGE-PORTE-03", "RGE-VOLET-04", "TVA-RENO-STD-05"])
        cond = self.by_key["Condition"]["usage_habitation"]
        self.assertEqual((cond["attribut"], cond["operateur"], cond["valeur"]), ("local_professionnel", "=", False))

    def test_accords(self):
        a = self.by_key["AccordCadre"]
        millet = a["Millet Portes & Fenêtres + 2026-06-30"]
        self.assertEqual((millet["actif"], millet["donnees_demo"], millet["remise_incluse_prix_achat"]), (False, True, None))
        self.assertTrue(all(x["donnees_demo"] for x in a.values()))
        self.assertTrue(self.by_key["Fournisseur"]["Atelier Michel (Fabrication)"]["interne"])


if __name__ == "__main__":
    unittest.main()
