// Contraintes d'unicité du graphe de connaissances (graph/ontologie.md §1.1, C8).
// Appliquées par graph/load_graph.py avant chaque chargement. Rejouables sans erreur.
CREATE CONSTRAINT produit_ref IF NOT EXISTS FOR (n:Produit) REQUIRE n.ref IS UNIQUE;
CREATE CONSTRAINT categorie_nom IF NOT EXISTS FOR (n:Categorie) REQUIRE n.nom IS UNIQUE;
CREATE CONSTRAINT fournisseur_nom IF NOT EXISTS FOR (n:Fournisseur) REQUIRE n.nom IS UNIQUE;
CREATE CONSTRAINT accord_id IF NOT EXISTS FOR (n:AccordCadre) REQUIRE n.accord_id IS UNIQUE;
CREATE CONSTRAINT regle_code IF NOT EXISTS FOR (n:Regle) REQUIRE n.code IS UNIQUE;
CREATE CONSTRAINT condition_code IF NOT EXISTS FOR (n:Condition) REQUIRE n.code IS UNIQUE;
CREATE CONSTRAINT source_catalogue_texte IF NOT EXISTS FOR (n:SourceCatalogue) REQUIRE n.texte IS UNIQUE;
CREATE CONSTRAINT source_reglementaire_texte IF NOT EXISTS FOR (n:SourceReglementaire) REQUIRE n.texte IS UNIQUE;
