# Ontologie du référentiel : Ateliers Michel

> Statut : **v0.2, brouillon à valider**.
> Source : `data/2-Referentiels-Ateliers-Michel.xlsx`, 3 feuilles, données fictives.
> Périmètre : la base graphe et l'ingestion du référentiel. Devis, chantiers, comptabilité et planning relèvent de la phase 2 (§10).
> Les points marqués [À valider] sont des hypothèses de lecture du classeur, et non des faits qui y figurent.

---

## 1. Choix de modélisation

- Neo4j (graphe de propriétés, Cypher), avec le pilote officiel Python. Les fichiers prévus par `docs/CONVENTIONS_CODE.md` (`schema.cypher`, `load_graph.py`) s'y appliquent.
- Les règles RGE et TVA vivent dans le graphe. On ne les recopie ni dans un prompt ni dans le front.
- Le code calcule le prix et la TVA à partir des valeurs du graphe. Chaque réponse cite la règle ou la source qu'elle utilise.
- Chaque nœud garde sa feuille et son numéro de ligne Excel (`feuille`, `ligne`), pour pouvoir citer la source.

## 2. Contenu du classeur

| Feuille | Lignes | Contenu |
|---|---|---|
| `Grille_Tarifs_Fournisseurs` | 14 | produits : référence, catégorie, fournisseur, dimensions, prix d'achat, coefficient, prix de vente, temps de pose, taux horaire, coefficient thermique, source |
| `Regles_RGE_2026` | 9 | règles : 4 d'éligibilité RGE, 2 de TVA, 3 de majoration de pose |
| `Accords_Fournisseurs` | 5 | accords-cadres : remise, date de fin, actif, note |

Contrôles faits au chargement de référence (script de lecture, aucune cellule corrigée) :
- Prix de vente = prix d'achat × coefficient : vrai pour 14 produits sur 14, arrondi au centime.
- Aucune référence dupliquée.
- Aucune donnée Sw dans le classeur : ni colonne, ni commentaire, ni feuille cachée.

## 3. Types de nœuds

| Type | Nombre | Clé | Propriétés principales |
|---|---|---|---|
| `Produit` | 14 | `ref` | designation, largeur_cm, hauteur_cm, prix_achat_ht, coefficient_marge, prix_vente_base_ht, temps_pose_h, taux_horaire_pose_ht, coef_uw_thermique, sw (nullable, vide pour les 14 produits), alertes |
| `Categorie` | 7 | `nom` | |
| `Fournisseur` | 6 | `nom` | interne (vrai pour « Atelier Michel (Fabrication) ») |
| `AccordCadre` | 5 | `fournisseur` | remise_pct, date_fin, actif, jours_avant_fin, expire, donnees_demo |
| `Regle` | 9 | `code` | famille, metrique (Uw, Ud, DeltaR ou vide), operateur, seuil, taux_tva_pct, majoration_temps_pose_pct, portee, condition_texte, mention_obligatoire |
| `Condition` | 8 | `code` | libellé (voir §6) |
| `SourceCatalogue` | 10 | `texte` | source du tarif (ex. « Tarif K-Line 2025 p.42 ») |
| `SourceReglementaire` | 9 | `texte` | base légale (ex. « CGI Art. 278-0 bis A ») |

Au total, 68 nœuds. Les 10 sources catalogue sont 10 chaînes distinctes pour 14 produits ; les 9 sources réglementaires correspondent chacune à une règle.

## 4. Relations

| Relation | De → vers | Cardinalité | Nombre | Propriétés |
|---|---|---|---|---|
| `APPARTIENT_A` | Produit → Categorie | n → 1 | 14 | |
| `FOURNI_PAR` | Produit → Fournisseur | n → 1 | 14 | |
| `A_NEGOCIE` | Fournisseur → AccordCadre | 1 → 0..1 | 5 | (Atelier Michel n'a pas d'accord) |
| `DOCUMENTE_PAR` | Produit → SourceCatalogue | n → 1 | 14 | |
| `FONDEE_SUR` | Regle → SourceReglementaire | n → 1 | 9 | |
| `S_APPLIQUE_A` | Regle → Categorie | n → n | 7 | [À valider] : déduit du texte, voir §7 |
| `EXIGE` | Regle → Condition | n → n | 11 | `logique` : ET ou OU |
| `ELIGIBLE_A` | Produit → Regle | n → n | 11 | calculée, voir §5 : statut, mesure, seuil, marge, a_la_limite |

Au total, 85 arêtes.

## 5. Éligibilité : règle explicite

Chaque arête `ELIGIBLE_A` est calculée au chargement. La mesure du produit est comparée au seuil de la règle, avec l'opérateur du texte (`<=` pour Uw et Ud, `>` pour ΔR).

Statut :
- `sw_inconnu` : fenêtres, pour RGE-FEN-01. La règle exige aussi Sw ≥ 0,30, qui est absent des données. Ce statut n'est jamais « éligible » d'office.
- `limite` : la mesure est égale au seuil. Valide car `<=`, mais sans marge.
- `confirme` : la mesure respecte le seuil avec de la marge.

Résultat au chargement :

| Règle | Statut | Produits |
|---|---|---|
| RGE-FEN-01 (Uw ≤ 1,30) | `sw_inconnu` (6) | KL-FEN-ALU-01 (1,30, limite), BOIS-FEN-CHENE-06 (1,30, limite), BOIS-FEN-MELEZE-13 (1,25), PVC-PORTE-FEN-05 (1,20), PVC-FEN-CONF-04 (1,15), PVC-OSCILLO-015 (1,15) |
| RGE-BAIE-02 (Uw ≤ 1,40) | `limite` (2) | KL-BAIE-ALU-02 (1,40), KL-BAIE-GALAND-14 (1,40) |
| RGE-PORTE-03 (Ud ≤ 1,40) | `confirme` (2) | KL-PORTE-ALU-03 (1,10), BOIS-PORTE-MASSIF-07 (1,25) |
| RGE-VOLET-04 (ΔR > 0,22) | `confirme` (1) | VR-ELEC-SOMFY-09 (0,25) |

Cas non éligibles, relevés :
- VR-SOLAIRE-BUB-08 : ΔR = 0,22, alors que le seuil est strict (« > 0,22 »). Il n'est pas éligible, et le produit porte l'alerte.
- AGENC-DRESSING-10 et AGENC-BIBLIO-12 : aucune règle RGE. Ils relèvent du taux normal de 20 % (TVA-NEUF-AGENC-06), sous conditions (§6).

Au total, 11 arêtes ELIGIBLE_A : 3 confirmées, 2 à la limite, 6 sans Sw.

## 6. Conditions et règles

| Règle | Taux TVA | Majoration pose | Condition (codes `Condition`) | Portée |
|---|---|---|---|---|
| RGE-FEN-01 | 5,5 % | 0 | `logement_plus_2_ans` ET `sw_ge_0_3` | fenêtres Alu, PVC, Bois |
| RGE-BAIE-02 | 5,5 % | 0 | `logement_plus_2_ans` | baies vitrées |
| RGE-PORTE-03 | 5,5 % | 0 | `logement_plus_2_ans` | portes d'entrée |
| RGE-VOLET-04 | 5,5 % | 0 | aucune condition d'âge dans le texte [À valider] | volets roulants |
| TVA-RENO-STD-05 | 10 % | 0 | `logement_plus_2_ans` | rénovation hors RGE |
| TVA-NEUF-AGENC-06 | 20 % | 0 | `logement_moins_2_ans` OU `local_professionnel` OU `agencement_mobilier_pur` | agencement sur mesure |
| MAJ-CHNT-DEPOSE-07 | 5,5 % | +25 % (temps MO) | `depose_integrale` | toutes poses |
| MAJ-CHNT-ACCES-08 | 5,5 % | +15 % (temps MO) | `etage_sans_ascenseur` | toutes poses |
| MAJ-CHNT-CENTRE-09 | 5,5 % | +10 % (temps MO) | `hyper_centre_abf` | toutes poses |

Les 8 conditions sont extraites du texte `Condition_Declenchement`. Leur logique ET/OU reste indicative [À valider].

## 7. Hypothèses à valider

1. Règle → catégories (`S_APPLIQUE_A`) : le fichier ne le dit qu'en texte. Lecture retenue : chaque règle RGE vise sa famille de produits, et TVA-NEUF-AGENC-06 vise l'agencement.
2. Portes : le seuil Ud est appliqué à la colonne `Coef_Uw_Thermique`, dont le nom parle d'Uw.
3. Volets : la colonne `Coef_Uw_Thermique` contient 0,22 et 0,25, alors que RGE-VOLET-04 parle de ΔR. Lecture retenue : la colonne porte ΔR pour les volets, et le seuil est strict.
4. Fenêtres RGE-FEN-01 : le texte exige aussi Sw ≥ 0,30, et aucune donnée Sw n'existe. Le statut reste `sw_inconnu` tant que Bruno ou le fournisseur ne le fournit pas.
5. Majorations : le « taux TVA 5,5 % » des trois lignes MAJ n'a pas de sens clair. Le graphe ne l'utilise pas pour l'instant.
6. Priorité des règles (RGE, puis rénovation à 10 %, puis 20 %) : le fichier ne l'écrit pas.
7. Volets sans condition d'âge : RGE-VOLET-04 ne mentionne pas la condition « logement de plus de 2 ans » que portent les autres règles RGE. Aucun `EXIGE` n'est donc ajouté.

## 8. Anomalies du classeur

- Accords « DONNÉES DE DÉMO » : les 5 notes le disent. Il faut les remplacer par les vrais accords de Bruno avant toute réponse commerciale.
- Accord Millet Portes & Fenêtres : inactif, expiré le 2026-06-30. Le produit BOIS-FEN-MELEZE-13 n'a donc pas d'accord actif.
- Accord Atelier Michel : absent, puisqu'il s'agit de fabrication interne. AGENC-DRESSING-10, AGENC-BIBLIO-12, BOIS-FEN-CHENE-06 et BOIS-PORTE-MASSIF-07 n'ont donc pas d'accord.
- Fin d'accord : K-Line, Deceuninck, Bubendorff et Somfy / Bubendorff expirent le 2026-12-31, soit 16 jours après la date de référence (2026-12-15). Alerte « accord qui expire ».
- Références : PVC-OSCILLO-015 a un format différent (3 chiffres au lieu de 2), et le numéro 11 manque dans la séquence.
- Uw vide pour les agencements : c'est normal, il n'y a pas de mesure thermique.
- Fournisseurs « Somfy / Bubendorff » et « Bubendorff » : deux noms distincts dans le classeur. Je les garde séparés tant que personne ne dit le contraire.

## 9. Questions ouvertes

- Sw des fenêtres (RGE-FEN-01) : à demander à Bruno ou aux fournisseurs. Sans lui, les 6 fenêtres restent `sw_inconnu`.
- Le rattachement règle → catégorie (§7.1) est-il le bon ?
- Les portes RGE-PORTE-03 : la colonne `Coef_Uw_Thermique` contient-elle bien Ud ?
- Les volets RGE-VOLET-04 : la condition « logement de plus de 2 ans » s'applique-t-elle ?
- Priorité entre règles TVA (RGE, rénovation, neuf) : qui décide, et où est-elle écrite ?

## 10. Phase 2 (hors périmètre de ce document)

Entités à ajouter quand les données de devis et de chantiers seront chargées : `Client`, `Chantier` (âge du logement, étage, ascenseur, hyper-centre), `Devis`, `LigneDevis`, `Facture`, `Intervention`, `Commercial`. Les transactions restent en SQL, et le graphe reçoit une projection reliée.

## 11. Ingestion

Trois phases, de la plus déterministe à la plus risquée :

1. Référentiel → graphe (ce document). Chargement idempotent avec `MERGE`, rejouable.
2. Tableurs et compta → nettoyage → SQL + graphe. Clients (17 graphies pour 12 clients réels), dates (4 formats), montants (texte, « € », espaces), statuts (8 graphies, plus les vides), TVA (7 graphies, plus les vides et « ? »), doublons (3 « DOUBLON » explicites, 15 « doublon ? »). Une valeur douteuse est signalée, jamais corrigée en silence. Aucun alias fournisseur n'est fusionné sans validation (Kpro, FenêtrAlu, Menuiz'Ouest, Leroy, Point P, hors référentiel).
3. Non structuré (PDF de devis, scans de factures, notes de chantier) : extraction par LLM ou OCR, puis validation humaine. Plus tard.

Règles d'ingestion : provenance sur chaque nœud, aucune donnée réelle dans le dépôt. La feuille « Feuil3 » du suivi de devis n'est pas ingérée, car elle contient un code de portail.

## 12. Prochaines étapes

1. Valider ce document avec Noah (§7 et §9).
2. Écrire `graph/schema.cypher` (contraintes d'unicité sur `Produit.ref`, `Regle.code`, `Categorie.nom`, `Fournisseur.nom`, `Condition.code`) et `graph/load_graph.py`.
3. Charger le référentiel, puis vérifier que les comptages (14 / 7 / 6 / 5 / 9 / 8 / 10 / 9) et les 11 `ELIGIBLE_A` correspondent.
4. Jeu des 10 questions de Bruno, pour contrôler les réponses sourcées.
