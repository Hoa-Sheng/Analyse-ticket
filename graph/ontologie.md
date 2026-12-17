# Ontologie du référentiel : Ateliers Michel

> Statut : **v2, à valider par Bruno.** Remplace la v0.2, dont le contenu encore utile est repris en §0, §8 et §9 (l'ancienne version reste dans l'historique Git).
> Sources, toutes fictives : `data/input_data/2-Referentiels-Ateliers-Michel.xlsx` (le « classeur », 3 feuilles) pour le référentiel. Pour les devis, dans `data/input_data/` : le suivi des devis 2026 (feuilles « suivi devis 2026 (vrai) » et « tarifs perso ») et les 5 devis PDF.
> Périmètre : base graphe et ingestion du référentiel, plus le schéma des devis et chantiers (C4, §1.2, §2.2, §3.5, §4.2). Restent en phase 2 : factures, compta, planning. Périmètre graphe et SQL : §7. Ingestion : §8.
> Principes conservés (D1) : les règles RGE et TVA vivent dans le graphe, jamais recopiées dans un prompt ou le front. Le code calcule depuis le graphe. Chaque réponse cite sa source par `feuille` et `ligne` (portée : `Produit`, `Regle`, `AccordCadre`, voir C8 ; pour les devis : `Devis` et `Ouvrage`, le PDF n'ayant que `fichier`).
> Les mentions « À VALIDER PAR BRUNO » marquent une information absente du classeur. Les hypothèses de lecture sont en §5.1 et les choix de modélisation en §6. Le reste est un fait du fichier source ou un calcul sur ces faits.

![Schéma du graphe](schema.svg)

Schéma généré depuis `graph/schema.dot` (commandes de régénération en tête du fichier). À mettre à jour avec ce document.

---

## 0. Choix de modélisation et contenu du classeur

Repris de la v0.2.

- Neo4j (graphe de propriétés, Cypher), avec le pilote officiel Python. Les fichiers prévus par `docs/CONVENTIONS_CODE.md` (`schema.cypher`, `load_graph.py`) s'y appliquent.
- Le graphe porte la connaissance de l'atelier, la base SQL porte l'activité (§7).

| Feuille | Lignes | Contenu |
|---|---|---|
| `Grille_Tarifs_Fournisseurs` | 14 | produits : référence, catégorie, fournisseur, dimensions, prix d'achat, coefficient, prix de vente, temps de pose, taux horaire, coefficient thermique, source |
| `Regles_RGE_2026` | 9 | règles : 4 d'éligibilité RGE, 2 de TVA, 3 de majoration de pose |
| `Accords_Fournisseurs` | 5 | accords-cadres : remise, date de fin, actif, note |

Contrôles faits au chargement de référence (script de lecture, aucune cellule corrigée) :
- Prix de vente = prix d'achat × coefficient : vrai pour 14 produits sur 14, arrondi au centime.
- Aucune référence dupliquée.
- Aucune donnée Sw dans le classeur : ni colonne, ni commentaire, ni feuille cachée.

---

## 1. Concepts

### 1.1 Référentiel

Total : **68 nœuds** (68 en v0.2, moins la condition `sw_ge_0_3`, plus la condition `usage_habitation`).

| Concept | Nb | Définition | Identifiant unique | Propriétés |
|---|---|---|---|---|
| `Produit` | 14 | Article de la grille tarifaire | `ref` | designation, largeur_cm, hauteur_cm, prix_achat_ht, coefficient_marge, prix_vente_base_ht, temps_pose_h, taux_horaire_pose_ht, `mesure_thermique`, `type_mesure` (Uw, Ud ou DeltaR), sw (nullable, vide pour les 14), feuille, ligne |
| `Categorie` | 7 | Famille de produits. Les 7 noms sont à lire dans le classeur. | `nom` | nom |
| `Fournisseur` | 6 | Fabricant ou fournisseur | `nom` | nom, interne (vrai pour « Atelier Michel (Fabrication) ») |
| `AccordCadre` | 5 | Accord de remise négocié avec un fournisseur | `accord_id` (fournisseur + date_fin) | accord_id, fournisseur, remise_pct, date_fin, actif, donnees_demo, remise_incluse_prix_achat (booléen nullable, À VALIDER PAR BRUNO), feuille, ligne |
| `Regle` | 9 | Règle RGE, TVA ou majoration de pose | `code` | code, famille, metrique (Uw, Ud, DeltaR ou vide), operateur, seuil, seuil_sw (0,30 pour RGE-FEN-01, vide ailleurs), operateur_sw (`>=` pour RGE-FEN-01, vide ailleurs), taux_tva_pct, taux_tva_source_pct, majoration_temps_pose_pct, portee, condition_texte, mention_obligatoire, logique_conditions (ET ou OU, À VALIDER PAR BRUNO), priorite (1 à 3 pour les 6 règles de TVA, vide pour les 3 MAJ, voir §3.6), feuille, ligne |
| `Condition` | 8 | Condition de déclenchement extraite de `Condition_Declenchement` (7), plus `usage_habitation` (§3.2) | `code` | code, libellé, attribut, operateur, valeur |
| `SourceCatalogue` | 10 | Source d'un tarif (ex. « Tarif K-Line 2025 p.42 ») | `texte` | texte |
| `SourceReglementaire` | 9 | Base légale (ex. « CGI Art. 278-0 bis A ») | `texte` | texte |

Contraintes d'unicité (C8) : `Produit.ref`, `Categorie.nom`, `Fournisseur.nom`, `Regle.code`, `Condition.code`, `AccordCadre.accord_id`, `SourceCatalogue.texte`, `SourceReglementaire.texte`.

Notes :
- `Produit.mesure_thermique` remplace `coef_uw_thermique`. `type_mesure` dit ce que la valeur mesure (Uw fenêtres et baies, Ud portes, DeltaR volets). Le lien type/produit est une lecture, voir §5 hypothèses 2 et 3.
- `Regle.taux_tva_pct` porte le taux de TVA appliqué par les règles RGE et TVA. Pour les 3 règles MAJ, le « 5,5 % » du classeur est déplacé vers `taux_tva_source_pct` et `taux_tva_pct` reste vide.
- `jours_avant_fin` et `expire` n'existent plus : calculés à la requête avec `date()` (voir question 7).
- `Condition.attribut`, `operateur`, `valeur` : voir §3.

### 1.2 Devis et chantiers (C4)

Total attendu : **415 nœuds**, comptés dans les fichiers. Rien n'est encore chargé.

| Concept | Nb | Définition | Identifiant unique | Propriétés |
|---|---|---|---|---|
| `Client` | 12 | Personne ou organisme qui demande un devis | `nom` (casse normalisée) | nom, graphies (liste des écritures trouvées) |
| `Devis` | 100 | Un devis : 95 du suivi (98 lignes moins 3 marquées « DOUBLON ») et 5 PDF | `devis_id` (source + numéro, ex. `suivi:2026-018`, `pdf:D2026-018`) | devis_id, numero_source, date (nullable), montant_ht, taux_tva_pct (nullable), tva_source, statut (nullable), statut_source, attestation_tva_fournie (booléen nullable), remarque, doublon_possible, fichier, feuille, ligne |
| `LigneDevis` | 195 | Une ligne d'un devis : 175 du suivi, 20 des PDF | `ligne_id` (devis_id + rang) | ligne_id, rang, libelle, type_ligne (ouvrage ou pose), quantite (nullable), montant_ht (nullable) |
| `Ouvrage` | 8 | Article tel que Bruno le nomme dans ses devis | `ref` de la feuille « tarifs perso » (ex. `PE-ALU`) | ref, libelle, prix_achat_ht, prix_vente, fournisseur_source, feuille, ligne |
| `Chantier` | 100 | Lieu des travaux. Un chantier par devis, faute d'adresse (À VALIDER PAR BRUNO). | `chantier_id` (= devis_id) | chantier_id, ville, annee_construction, local_professionnel, agencement_mobilier_pur, depose_integrale, etage_sans_ascenseur, hyper_centre_abf (tous nullables sauf chantier_id) |

Contraintes d'unicité ajoutées : `Client.nom`, `Devis.devis_id`, `LigneDevis.ligne_id`, `Ouvrage.ref`, `Chantier.chantier_id`.

Notes :
- Les valeurs brutes restent dans `tva_source`, `statut_source` et `numero_source`. Une valeur vide ou « ? » donne une propriété vide, jamais une valeur devinée.
- Le suivi ne donne ni quantité ni prix par ligne : `quantite` et `montant_ht` n'existent que pour les PDF.
- `Ouvrage.fournisseur_source` garde le texte de Bruno (kpro, FenêtrAlu, Menuiz'Ouest). Ces noms ne sont pas dans le référentiel : aucun lien vers `Fournisseur`.
- Vide veut dire « inconnu » sur `Chantier`, pas « faux ».

## 2. Relations

### 2.1 Référentiel

Total : **124 arêtes** (85 en v0.2).

| Source | Relation | Cible | Cardinalité | Nb | Exemple |
|---|---|---|---|---|---|
| `Produit` | `APPARTIENT_A` | `Categorie` | n → 1 | 14 | KL-FEN-ALU-01 → sa catégorie (nom à lire dans le classeur) |
| `Produit` | `FOURNI_PAR` | `Fournisseur` | n → 1 | 14 | AGENC-DRESSING-10 → Atelier Michel (Fabrication) |
| `Fournisseur` | `A_NEGOCIE` | `AccordCadre` | 1 → 0..n | 5 | Millet Portes & Fenêtres → accord_id « Millet Portes & Fenêtres + 2026-06-30 » (inactif). Atelier Michel : 0 accord. |
| `Produit` | `DOCUMENTE_PAR` | `SourceCatalogue` | n → 1 | 14 | un produit → « Tarif K-Line 2025 p.42 » (produit à lire dans le classeur) |
| `Regle` | `FONDEE_SUR` | `SourceReglementaire` | n → 1 | 9 | une règle → « CGI Art. 278-0 bis A » (règle à lire dans le classeur) |
| `Regle` | `S_APPLIQUE_A` | `Categorie` | n → n | 41 | TVA-NEUF-AGENC-06 → catégorie agencement (nom à lire). Détail : 6 arêtes RGE, 21 MAJ (3 × 7 catégories), 14 TVA à 10 % et 20 % (2 × 7 catégories). |
| `Regle` | `EXIGE` | `Condition` | n → n | 15 | TVA-NEUF-AGENC-06 → `logement_moins_2_ans`. Dont 5 vers `usage_habitation` (4 règles RGE et TVA-RENO-STD-05). |
| `Produit` | `EVALUE_POUR` | `Regle` | n → n | 12 | KL-BAIE-ALU-02 → RGE-BAIE-02. Propriétés : statut, mesure, seuil, marge, a_la_limite |

Détail des nombres : 14 + 14 + 5 + 14 + 9 + 41 + 15 + 12 = 124.

Notes :
- `EVALUE_POUR` (ex-`ELIGIBLE_A`) est calculée au chargement. `statut` : `conforme`, `non_conforme`, `indetermine`. `a_la_limite` (booléen) reste.
- `EXIGE` ne porte plus de propriété `logique`. La logique ET/OU est sur `Regle.logique_conditions`.
- `S_APPLIQUE_A` est déduite du texte (À VALIDER PAR BRUNO). TVA-RENO-STD-05 et TVA-NEUF-AGENC-06 visent les 7 catégories : leur texte parle du logement et des travaux, pas d'une famille de produits.
- Chaque relation relie deux concepts définis en §1.

### 2.2 Devis et chantiers (C4)

Total attendu : **602 arêtes**.

| Source | Relation | Cible | Cardinalité | Nb | Exemple |
|---|---|---|---|---|---|
| `Devis` | `POUR_CLIENT` | `Client` | n → 1 | 100 | pdf:D98 → M. Le Goff |
| `Devis` | `CONTIENT` | `LigneDevis` | 1 → 1..n | 195 | pdf:D98 → « 2 x Fenêtre alu 1 vantail » |
| `LigneDevis` | `PORTE_SUR` | `Ouvrage` | n → 0..1 | 190 | « 2 x Fenêtre alu 1 vantail » → FEN-ALU-1V. Les 5 lignes de pose n'ont pas d'ouvrage. |
| `Ouvrage` | `CORRESPOND_A` | `Produit` | n → n | 7 | PE-ALU → KL-PORTE-ALU-03. Propriété : statut (`a_valider` ou `valide`) |
| `Devis` | `CONCERNE` | `Chantier` | 1 → 1 | 100 | suivi:2026-024 → son chantier à Angers |
| `Chantier` | `SATISFAIT` | `Condition` | n → n | 10 | chantier de suivi:2026-024 → `etage_sans_ascenseur` |

Détail des nombres : 100 + 195 + 190 + 7 + 100 + 10 = 602.

Les 7 correspondances `CORRESPOND_A` sont des propositions, toutes au statut `a_valider` :

| Ouvrage | Produit proposé | Prix de vente : tarifs perso / classeur |
|---|---|---|
| FEN-PVC-2V, Fenêtre PVC 2 vantaux | PVC-FEN-CONF-04 | 612 / 435,00 |
| PF-PVC, Porte-fenêtre PVC | PVC-PORTE-FEN-05 | 890 / 710,40 |
| PE-ALU, Porte d'entrée alu | KL-PORTE-ALU-03 | ~2150 / 2 030,00 |
| BAIE-ALU-240, Baie coulissante alu 240 | KL-BAIE-ALU-02 | 2380 / 1 470,00 |
| VR-ELEC, Volet roulant électrique | VR-ELEC-SOMFY-09 | ~495 / 710,50 |
| FEN-BOIS-2V, Fenêtre bois 2 vantaux | BOIS-FEN-CHENE-06 ou BOIS-FEN-MELEZE-13 | 780 / 1 152,00 ou 902,80 |
| FEN-ALU-1V, Fenêtre alu 1 vantail | aucun (KL-FEN-ALU-01 a 2 vantaux) | 540 / - |
| VB-BOIS, Volet battant bois | aucun (pas de volet battant au classeur) | ~380 / - |

## 3. Règles métier

### 3.1 Les 9 règles

| Règle | Taux TVA (`taux_tva_pct`) | Majoration pose | Condition (`EXIGE`) | Portée | Priorité |
|---|---|---|---|---|---|
| RGE-FEN-01 | 5,5 % | 0 | `logement_plus_2_ans` ET `usage_habitation`. Sw : `seuil_sw` 0,30, `operateur_sw` `>=` | fenêtres Alu, PVC, Bois | 2 |
| RGE-BAIE-02 | 5,5 % | 0 | `logement_plus_2_ans` ET `usage_habitation` | baies vitrées | 2 |
| RGE-PORTE-03 | 5,5 % | 0 | `logement_plus_2_ans` ET `usage_habitation` | portes d'entrée | 2 |
| RGE-VOLET-04 | 5,5 % | 0 | `usage_habitation` (logement de plus de 2 ans : À VALIDER PAR BRUNO) | volets roulants | 2 |
| TVA-RENO-STD-05 | 10 % | 0 | `logement_plus_2_ans` ET `usage_habitation` | rénovation hors RGE (7 catégories) | 3 |
| TVA-NEUF-AGENC-06 | 20 % | 0 | `logement_moins_2_ans` OU `local_professionnel` OU `agencement_mobilier_pur` (OU : À VALIDER PAR BRUNO) | logement neuf, local professionnel ou agencement (7 catégories) | 1 |
| MAJ-CHNT-DEPOSE-07 | vide (`taux_tva_source_pct` = 5,5 %) | +25 % (temps MO) | `depose_integrale` | toutes poses (7 catégories) | - |
| MAJ-CHNT-ACCES-08 | vide (`taux_tva_source_pct` = 5,5 %) | +15 % (temps MO) | `etage_sans_ascenseur` | toutes poses (7 catégories) | - |
| MAJ-CHNT-CENTRE-09 | vide (`taux_tva_source_pct` = 5,5 %) | +10 % (temps MO) | `hyper_centre_abf` | toutes poses (7 catégories) | - |

Opérateurs de seuil : `<=` pour Uw et Ud, `>` pour ΔR (strict), lus dans le texte du classeur.

### 3.2 Les 8 conditions

L'attribut se lit sur `Chantier` (§1.2) quand il est connu. Sinon, Bruno le donne dans la question. `age_logement_ans` n'est pas stocké : il se calcule avec `Chantier.annee_construction` et `Devis.date`. Les noms d'attributs et opérateurs sont une proposition de lecture : À VALIDER PAR BRUNO.

| Code | attribut | operateur | valeur |
|---|---|---|---|
| `logement_plus_2_ans` (libellé : « Logement de 2 ans ou plus ») | age_logement_ans | `>=` | 2 |
| `logement_moins_2_ans` | age_logement_ans | `<` | 2 |
| `local_professionnel` | local_professionnel | `=` | vrai |
| `agencement_mobilier_pur` | agencement_mobilier_pur | `=` | vrai |
| `depose_integrale` | depose_integrale | `=` | vrai |
| `etage_sans_ascenseur` | etage_sans_ascenseur | `=` | vrai |
| `hyper_centre_abf` | hyper_centre_abf | `=` | vrai |
| `usage_habitation` | local_professionnel | `=` | faux |

Seuil de 2 ans : `>=`, décision de Hoa du 2026-12-16. Le classeur écrit « > 2 ans ». Avec `>=` et `<`, tout âge connu tombe dans une seule des deux conditions.

Attention : `annee_construction` ne donne que l'année. Un âge calculé de 2 peut cacher un logement achevé depuis moins de 2 ans. Dans ce cas, demander la date d'achèvement.

`usage_habitation` ne demande aucune information nouvelle : elle lit le même attribut que `local_professionnel`, avec la valeur inverse. Elle rend chaque règle juste lue seule : sans elle, RGE-FEN-01 évaluée hors de l'ordre du §3.6 donnerait 5,5 % pour un local professionnel. Les textes de RGE-FEN-01 à RGE-PORTE-03 et de TVA-RENO-STD-05 parlent de « logement » (voir H15).

La condition `sw_ge_0_3` n'existe plus comme `Condition` : elle est portée par `Regle.seuil_sw` et `Regle.operateur_sw`.

### 3.3 Les 12 évaluations `EVALUE_POUR`

La mesure est `Produit.mesure_thermique`, comparée à `Regle.seuil` avec `Regle.operateur`.

| Règle | Produit | mesure | statut | a_la_limite |
|---|---|---|---|---|
| RGE-FEN-01 (Uw `<=` 1,30) | KL-FEN-ALU-01 | 1,30 | indetermine | oui |
| RGE-FEN-01 | BOIS-FEN-CHENE-06 | 1,30 | indetermine | oui |
| RGE-FEN-01 | BOIS-FEN-MELEZE-13 | 1,25 | indetermine | non |
| RGE-FEN-01 | PVC-PORTE-FEN-05 | 1,20 | indetermine | non |
| RGE-FEN-01 | PVC-FEN-CONF-04 | 1,15 | indetermine | non |
| RGE-FEN-01 | PVC-OSCILLO-015 | 1,15 | indetermine | non |
| RGE-BAIE-02 (Uw `<=` 1,40) | KL-BAIE-ALU-02 | 1,40 | conforme | oui |
| RGE-BAIE-02 | KL-BAIE-GALAND-14 | 1,40 | conforme | oui |
| RGE-PORTE-03 (Ud `<=` 1,40) | KL-PORTE-ALU-03 | 1,10 | conforme | non |
| RGE-PORTE-03 | BOIS-PORTE-MASSIF-07 | 1,25 | conforme | non |
| RGE-VOLET-04 (DeltaR `>` 0,22) | VR-ELEC-SOMFY-09 | 0,25 | conforme | non |
| RGE-VOLET-04 | VR-SOLAIRE-BUB-08 | 0,22 | non_conforme (seuil strict) | À VALIDER PAR BRUNO (mesure égale au seuil) |

Totaux : 5 conforme, 6 indetermine, 1 non_conforme. À la limite : 4 certaines (KL-FEN-ALU-01, BOIS-FEN-CHENE-06, KL-BAIE-ALU-02, KL-BAIE-GALAND-14).

AGENC-DRESSING-10 et AGENC-BIBLIO-12 : aucune règle RGE, donc aucune arête `EVALUE_POUR`. Le lien vers TVA-NEUF-AGENC-06 passe par la catégorie (`S_APPLIQUE_A`).

### 3.4 Règles de prudence

| Si | Alors |
|---|---|
| `Produit.mesure_thermique` ne respecte pas `Regle.seuil` | `statut` = `non_conforme`, que Sw soit connu ou non. |
| `Produit.mesure_thermique` respecte `Regle.seuil`, la règle a un `seuil_sw` et `Produit.sw` est vide | `statut` = `indetermine`. Jamais « conforme » d'office. Dire que Sw manque. |
| `a_la_limite` est vrai | Signaler le cas dans la réponse. |
| `AccordCadre.donnees_demo` est vrai | Ne pas présenter la remise comme réelle. Écrire « donnée de démo ». |
| `AccordCadre.actif` est faux ou `date_fin` < `date()` | Dire que l'accord est inactif ou expiré. Ne pas l'appliquer. |
| `AccordCadre.remise_incluse_prix_achat` est vide | Interdit de calculer un prix remisé. Répondre « À VALIDER PAR BRUNO ». |
| Plusieurs règles de TVA visent le même produit | Les examiner par `Regle.priorite` croissante (§3.6). Ne jamais donner un taux par défaut quand une information manque. |
| Une valeur de chantier (âge, étage, etc.) n'est pas donnée | La demander à Bruno, ne pas la supposer. Phase 2 : lui proposer les couples [condition, règle] possibles (`docs/axe_amelioration.md` §2). |

### 3.5 Règles sur les devis et chantiers (C4)

| Si | Alors |
|---|---|
| Une propriété de `Chantier` est connue et respecte `Condition.operateur` et `valeur` | Créer `SATISFAIT`, évalué à la date du devis. |
| La propriété de `Chantier` est vide | Pas de `SATISFAIT`. Répondre « inconnu » et demander à Bruno. |
| `Devis.remarque` contient « 3e étage sans asc. » | `Chantier.etage_sans_ascenseur` = vrai (10 devis). |
| `Devis.taux_tva_pct` = 5,5 et `attestation_tva_fournie` est faux | Alerter : attestation non fournie (2 PDF : D2026-099 et D98). |
| `Devis.taux_tva_pct` = 5,5 et `attestation_tva_fournie` est vide | Dire « attestation inconnue », pas « manquante » (les 42 devis à 5,5 % du suivi). |
| `CORRESPOND_A.statut` = `a_valider` | Ne calculer ni prix ni éligibilité RGE d'un devis par ce lien. Dire que la correspondance est à valider. |
| `Devis.doublon_possible` est vrai | Signaler le cas (15 devis « doublon ? »). Ne pas fusionner. |
| Deux sources donnent le même numéro | Garder deux `Devis` distincts (voir §5.3). |

### 3.6 Les « sinon » : quoi faire quand une condition n'est pas remplie

Une règle donne **vrai**, **faux** ou **inconnu**. « Faux » et « inconnu » n'ont pas la même suite :

| Résultat de la règle | Suite |
|---|---|
| vrai | Prendre son taux et s'arrêter. |
| faux | Passer à la règle suivante : c'est le « sinon ». |
| inconnu | Phase 1 (actuelle) : s'arrêter, ne retenir aucun taux, dire quelle information manque et la demander à Bruno. Phase 2 (à implémenter) : proposer à Bruno les couples [condition, règle] possibles, par exemple [Sw >= 0,30 → RGE-FEN-01, 5,5 %] et [Sw < 0,30 → TVA-RENO-STD-05, 10 %], et retenir celui qu'il choisit (`docs/axe_amelioration.md` §2). |

**TVA**, par `Regle.priorite` croissante :

| Priorité | Règle | Vraie si | Taux |
|---|---|---|---|
| 1 | TVA-NEUF-AGENC-06 | `logement_moins_2_ans` OU `local_professionnel` OU `agencement_mobilier_pur` | 20 % |
| 2 | RGE-FEN-01, RGE-BAIE-02, RGE-PORTE-03 ou RGE-VOLET-04 | sinon, `EVALUE_POUR.statut` = `conforme` et conditions `EXIGE` remplies | 5,5 % |
| 3 | TVA-RENO-STD-05 | sinon, `logement_plus_2_ans` et `usage_habitation` | 10 % |
| fin | aucune | sinon (ouvrage sans produit correspondant, par exemple VB-BOIS) | Aucun taux. Répondre « aucune règle trouvée » et demander à Bruno. |

Lecture des valeurs :
- `EVALUE_POUR.statut` : `conforme` donne vrai, `non_conforme` donne faux, `indetermine` donne inconnu.
- Règle en OU : vraie si une condition est vraie, fausse si toutes sont fausses, inconnue sinon.
- `agencement_mobilier_pur` est vrai pour les produits d'agencement (le classeur cite « dressings, meubles sur mesure ») et faux pour les autres. À VALIDER PAR BRUNO.
- Si Bruno parle d'un « logement », `local_professionnel` est faux, donc `usage_habitation` est vrai.

Exemples :

| Cas | Réponse | Pourquoi |
|---|---|---|
| KL-PORTE-ALU-03, logement de 5 ans | 5,5 % | Priorité 1 fausse, RGE-PORTE-03 conforme |
| KL-PORTE-ALU-03, logement de 2 ans pile | 5,5 % | `>=` : 2 ans suffisent |
| KL-PORTE-ALU-03, logement de 1 an | 20 % | `logement_moins_2_ans` vrai |
| VR-SOLAIRE-BUB-08, logement de 5 ans | 10 % | RGE-VOLET-04 non conforme, donc TVA-RENO-STD-05 |
| KL-FEN-ALU-01, logement de 5 ans | inconnu | Sw absent : demander le Sw. Phase 2 : proposer [Sw >= 0,30 → 5,5 %] ou [Sw < 0,30 → 10 %] |
| KL-PORTE-ALU-03, âge non donné | inconnu | Demander l'âge du logement |
| AGENC-DRESSING-10 | 20 % | `agencement_mobilier_pur` vrai, quel que soit l'âge |
| PVC-FEN-CONF-04, local professionnel de 10 ans | 20 % | Priorité 1 vraie (`local_professionnel`). RGE-FEN-01 et TVA-RENO-STD-05 sont fausses de toute façon (`usage_habitation` faux) |

**Majorations de pose** (chaque règle MAJ est examinée seule) : condition vraie, ajouter son pourcentage ; fausse, 0 % ; inconnue, demander à Bruno. Cumul : les pourcentages s'additionnent (Q7 tranchée). Portée de MAJ-CHNT-DEPOSE-07 et condition « accès difficile » de MAJ-CHNT-ACCES-08 : voir Q15 et Q16.

**Accords fournisseurs** : accord actif et non expiré, voir §3.4. Sinon, aucune remise et alerte « hors accord ». Pas d'alerte si `Fournisseur.interne` est vrai.

## 4. Questions que Bruno pourrait poser

### 4.1 Dix questions sur le référentiel

Les valeurs de chantier (âge du logement, étage, etc.) sont des paramètres donnés par Bruno, comparés à `Condition.attribut`, `operateur` et `valeur`.

| N° | Question | Chemin dans le graphe | Propriétés lues |
|---|---|---|---|
| 1 | Quel taux de TVA pour KL-PORTE-ALU-03 sur un logement de 5 ans ? | `(Produit {ref:'KL-PORTE-ALU-03'})-[:APPARTIENT_A]->(Categorie)<-[:S_APPLIQUE_A]-(Regle)-[:EXIGE]->(Condition)` et `(Produit)-[:EVALUE_POUR]->(Regle)` | `Regle.priorite`, `taux_tva_pct`, `EVALUE_POUR.statut`, `Condition.attribut`, `operateur`, `valeur` (comparés à 5). Réponse : 5,5 % (§3.6). |
| 2 | Quels produits sont conformes RGE ? | `(Produit)-[e:EVALUE_POUR]->(Regle)` avec `e.statut='conforme'` | `Produit.ref`, `Regle.code`, `e.mesure`, `e.seuil` |
| 3 | Pourquoi KL-FEN-ALU-01 n'est-il pas éligible d'office ? | `(Produit {ref:'KL-FEN-ALU-01'})-[e:EVALUE_POUR]->(Regle {code:'RGE-FEN-01'})` | `e.statut`, `Produit.sw`, `Regle.seuil_sw`, `operateur_sw` |
| 4 | Quels produits sont à la limite du seuil ? | `(Produit)-[e:EVALUE_POUR]->(Regle)` avec `e.a_la_limite=true` | `e.mesure`, `e.seuil`, `e.marge`, `e.statut` |
| 5 | Sur quoi repose RGE-BAIE-02 ? | `(Regle {code:'RGE-BAIE-02'})-[:FONDEE_SUR]->(SourceReglementaire)` | `SourceReglementaire.texte`, `Regle.feuille`, `Regle.ligne` |
| 6 | D'où vient le prix de KL-FEN-ALU-01 ? | `(Produit {ref:'KL-FEN-ALU-01'})-[:DOCUMENTE_PAR]->(SourceCatalogue)` | `SourceCatalogue.texte`, `Produit.prix_vente_base_ht`, `feuille`, `ligne` |
| 7 | Quels accords expirent dans moins de 30 jours ? | `(Fournisseur)-[:A_NEGOCIE]->(AccordCadre)` | `date_fin`, `actif`, `donnees_demo`, jours restants calculés par `duration.inDays(date(), date_fin).days`, gardés entre 0 et 30 (un accord déjà expiré donne un nombre négatif) |
| 8 | Quel prix remisé pour BOIS-FEN-MELEZE-13 ? | `(Produit {ref:'BOIS-FEN-MELEZE-13'})-[:FOURNI_PAR]->(Fournisseur)-[:A_NEGOCIE]->(AccordCadre)` | `prix_achat_ht`, `remise_pct`, `remise_incluse_prix_achat`, `actif`, `date_fin`. Réponse bloquée si `remise_incluse_prix_achat` est vide. |
| 9 | Quel temps de pose pour VR-ELEC-SOMFY-09 avec dépose intégrale ? | `(Produit {ref:'VR-ELEC-SOMFY-09'})-[:APPARTIENT_A]->(Categorie)<-[:S_APPLIQUE_A]-(Regle)-[:EXIGE]->(Condition {code:'depose_integrale'})` | `temps_pose_h`, `taux_horaire_pose_ht`, `Regle.majoration_temps_pose_pct`. Cumul de plusieurs majorations : À VALIDER PAR BRUNO. |
| 10 | Quelle TVA pour AGENC-DRESSING-10 chez un local professionnel ? | `(Produit {ref:'AGENC-DRESSING-10'})-[:APPARTIENT_A]->(Categorie)<-[:S_APPLIQUE_A]-(Regle)-[:EXIGE]->(Condition {code:'local_professionnel'})` | `Regle.taux_tva_pct`, `logique_conditions`, `priorite`. Réponse : 20 % (§3.6). |

### 4.2 Cinq questions sur les devis (C4)

| N° | Question | Chemin dans le graphe | Propriétés lues |
|---|---|---|---|
| 11 | Quels devis à 5,5 % n'ont pas d'attestation ? | `(Devis {taux_tva_pct:5.5})` | `attestation_tva_fournie`, `numero_source`, `fichier`. Séparer « non fournie » et « inconnue ». |
| 12 | Quels devis sont en étage sans ascenseur, et avec quelle majoration ? | `(Devis)-[:CONCERNE]->(Chantier)-[:SATISFAIT]->(Condition {code:'etage_sans_ascenseur'})<-[:EXIGE]-(Regle)` | `Devis.numero_source`, `Regle.code`, `Regle.majoration_temps_pose_pct` |
| 13 | Quels devis contiennent une porte d'entrée alu ? | `(Devis)-[:CONTIENT]->(LigneDevis)-[:PORTE_SUR]->(Ouvrage {ref:'PE-ALU'})` | `Devis.numero_source`, `Devis.statut`, `LigneDevis.quantite` |
| 14 | Quels devis sont signés pour Mme Pasquier ? | `(Client {nom:'Mme Pasquier'})<-[:POUR_CLIENT]-(Devis {statut:'signe'})` | `numero_source`, `date`, `montant_ht`, `doublon_possible` |
| 15 | Le taux de TVA du devis D2026-024 est-il justifié ? | `(Devis {devis_id:'suivi:2026-024'})-[:CONCERNE]->(Chantier)`, puis `(Chantier)-[:SATISFAIT]->(Condition)<-[:EXIGE]-(Regle)` | `Devis.taux_tva_pct`, `Chantier.annee_construction`, `Regle.taux_tva_pct`. Aujourd'hui : « impossible à dire, âge du logement inconnu ». |

## 5. Points à valider par Bruno

### 5.1 Hypothèses

| N° | Hypothèse (lecture des sources, pas un fait) |
|---|---|
| H1 | `S_APPLIQUE_A` : le classeur ne le dit qu'en texte. Lecture retenue : chaque règle RGE vise sa famille. Les règles MAJ, TVA-RENO-STD-05 et TVA-NEUF-AGENC-06 visent les 7 catégories. |
| H2 | Portes : le seuil Ud est appliqué à la colonne `Coef_Uw_Thermique`, dont le nom parle d'Uw. `type_mesure` = Ud est une lecture. |
| H3 | Volets : la colonne contient 0,22 et 0,25 alors que RGE-VOLET-04 parle de ΔR. Lecture : elle porte ΔR, seuil strict. |
| H4 | Fenêtres : RGE-FEN-01 exige aussi Sw >= 0,30 et aucune donnée Sw n'existe. Statut `indetermine` tant que Bruno ou le fournisseur ne la donne pas. |
| H5 | Majorations : le « taux TVA 5,5 % » des 3 lignes MAJ n'a pas de sens clair. Il est rangé dans `taux_tva_source_pct`, non utilisé. |
| H6 | Priorité des règles (§3.6). RGE avant 10 % : écrit dans le classeur (TVA-RENO-STD-05 vise les travaux « ne répondant pas aux critères RGE »). 20 % en premier : choix de modélisation, non écrit. |
| H7 | Volets : RGE-VOLET-04 ne cite pas la condition « logement de plus de 2 ans ». Aucun `EXIGE` ajouté. |
| H8 | Noms d'attributs et valeurs des 8 conditions (§3.2). Le `>=` des 2 ans est une décision de Hoa, le classeur écrit « > 2 ans ». |
| H9 | `logique_conditions` : ET ou OU pour chaque règle, notamment OU pour TVA-NEUF-AGENC-06. |
| H10 | Un chantier par devis : le suivi donne une ville, pas d'adresse. Deux devis d'un même client dans la même ville restent deux chantiers. |
| H11 | `Devis.montant_ht` : la colonne « montant » du suivi ne dit pas HT ou TTC. Lecture HT, car les devis à un seul ouvrage sont des multiples du prix « tarifs perso » (ex. 8600 = 4 × 2150). |
| H12 | `CORRESPOND_A` : rapprochement fait sur le libellé. Tous les prix de vente diffèrent entre « tarifs perso » et le classeur. |
| H13 | Statuts : « SIGNE » et « signé » donnent `signe`. « ok » (9 devis) n'est pas interprété. |
| H14 | Dates sans année (ex. « 11/10 ») : lues en 2026, d'après le titre du fichier. |
| H15 | `usage_habitation` : les règles RGE et TVA-RENO-STD-05 parlent de « logement », lu comme un usage d'habitation. Pour RGE-VOLET-04, dont le texte ne cite pas le logement, la condition est ajoutée par cohérence avec les autres règles RGE. |

### 5.2 Questions ouvertes

| N° | Question |
|---|---|
| Q1 | Quel est le Sw des fenêtres (RGE-FEN-01) ? À demander à Bruno ou aux fournisseurs. |
| Q2 | Le rattachement règle → catégorie (H1) est-il le bon, y compris les 7 catégories pour les TVA à 10 % et 20 % ? |
| Q3 | La colonne `Coef_Uw_Thermique` contient-elle bien Ud pour les portes (RGE-PORTE-03) ? |
| Q4 | La condition « logement de plus de 2 ans » s'applique-t-elle aux volets (RGE-VOLET-04) ? |
| Q5 | L'ordre du §3.6 (20 %, puis 5,5 %, puis 10 %) est-il le bon, surtout pour les volets et les locaux professionnels ? |
| Q6 | La remise (`remise_pct`) est-elle déjà incluse dans `prix_achat_ht` ? (`remise_incluse_prix_achat`) |
| Q7 | Comment se cumulent les majorations de pose MAJ-07, 08 et 09 ? **Tranchée** : elles s'additionnent (journal, 2026-12-17). |
| Q8 | VR-SOLAIRE-BUB-08 (ΔR = 0,22, seuil strict) : faut-il le marquer `a_la_limite` ? |
| Q9 | Où trouver l'année de construction des logements ? Ni le suivi ni les PDF ne la donnent, et la TVA réduite en dépend. |
| Q10 | Les 7 correspondances ouvrage → produit (§2.2) sont-elles bonnes ? Quel tarif fait foi ? |
| Q11 | Que veut dire le statut « ok » ? Et un statut vide (22 devis) ? |
| Q12 | Quelle date compte pour l'âge du logement : celle du devis ou celle des travaux ? |
| Q13 | À quels devis se rattachent les notes de chantier (Gaudin « maison 1978 », Pasquier « 3e étage SANS ascenseur », SCI Tilleuls « local commercial au RDC ») ? |
| Q14 | « 215 x 90 cm » : hauteur × largeur ? `largeur_cm` et `hauteur_cm` semblent inversés, car KL-PORTE-ALU-03 aurait 215 cm de large. |
| Q15 | MAJ-CHNT-DEPOSE-07 parle de l'« ancien dormant » : la dépose intégrale s'applique-t-elle aux agencements (dressing, bibliothèque) ? |
| Q16 | MAJ-CHNT-ACCES-08 dit « ou accès difficile nécessitant manutention manuelle lourde » : quelle condition, en plus de l'étage sans ascenseur, déclenche cette majoration ? |

### 5.3 Anomalies des sources (faits)

| Anomalie | Détail |
|---|---|
| Accords « DONNÉES DE DÉMO » | Les 5 notes le disent. À remplacer par les vrais accords de Bruno avant toute réponse commerciale. |
| Millet Portes & Fenêtres | Accord inactif, expiré le 2026-06-30. BOIS-FEN-MELEZE-13 n'a pas d'accord actif. |
| Atelier Michel | Pas d'accord (fabrication interne). AGENC-DRESSING-10, AGENC-BIBLIO-12, BOIS-FEN-CHENE-06 et BOIS-PORTE-MASSIF-07 n'ont pas d'accord. |
| Fins d'accord au 2026-12-31 | K-Line, Deceuninck, Bubendorff et Somfy / Bubendorff. Alerte « accord qui expire », jours restants calculés avec `date()`. |
| Références | PVC-OSCILLO-015 a un format différent (3 chiffres). Le numéro 11 manque. |
| Mesure thermique vide pour les agencements | Normal : pas de mesure thermique. |
| Fournisseurs | « Somfy / Bubendorff » et « Bubendorff » sont deux noms distincts, gardés séparés sans avis contraire. |
| Numéro D2026-018 en double | Mme Pasquier dans le suivi, Mairie de Saint-Sylvain dans le PDF. Le numéro seul ne peut pas identifier un devis. |
| PDF absents du suivi | D2026-099 et D98 : le suivi s'arrête au numéro 95. |
| Noms des PDF | Le nom du fichier ne correspond pas au client (ex. `devis_Pasquier_3.pdf` est au nom de Mme Bertrand-Lemoine). Se fier au contenu. |
| TVA du suivi | 20 devis sur 95 ont une TVA vide ou « ? ». |
| Feuille « Feuil3 » du suivi | Non lue et non ingérée : elle contient un code de portail (§8). |

## 6. Journal des changements

| Avant | Après | ID |
|---|---|---|
| Relation `ELIGIBLE_A`, statuts `sw_inconnu`, `limite`, `confirme`, 11 arêtes | Relation `EVALUE_POUR`, statuts `conforme`, `non_conforme`, `indetermine`, `a_la_limite` gardé, 12 arêtes (ajout VR-SOLAIRE-BUB-08 → RGE-VOLET-04) | C1 |
| `S_APPLIQUE_A` : 7 arêtes, règles MAJ non reliées | 3 règles MAJ reliées aux 7 catégories (+21, total 28) | C2 |
| Taux « 5,5 % » dans `taux_tva_pct` des règles MAJ | Déplacé vers `taux_tva_source_pct`, `taux_tva_pct` vide | C2 |
| Catégories de TVA-RENO-STD-05 et priorité des règles non traitées | `Regle.priorite` et catégories : À VALIDER PAR BRUNO | C2 |
| `Condition` : code et libellé seulement | Ajout de `attribut`, `operateur`, `valeur` | C3 |
| `EXIGE.logique` (ET/OU) sur l'arête | `Regle.logique_conditions` (ET/OU), À VALIDER PAR BRUNO | C3 |
| `coef_uw_thermique` | `mesure_thermique` + `type_mesure` (Uw, Ud, DeltaR) | C5 |
| Condition `sw_ge_0_3` (8 conditions, 11 `EXIGE`) | `Regle.seuil_sw` = 0,30 et `operateur_sw` = `>=` ; 7 conditions, 10 `EXIGE` | C5 |
| `AccordCadre.jours_avant_fin`, `expire` stockés | Supprimés, calculés à la requête avec `date()` | C6 |
| Clé `AccordCadre` = `fournisseur` | Clé `accord_id` (fournisseur + date_fin) | C6 |
| `A_NEGOCIE` : 1 → 0..1 | 1 → 0..n | C6 |
| Aucune garde sur le prix remisé | `AccordCadre.remise_incluse_prix_achat` (booléen nullable). Calcul interdit tant qu'il est vide. | C7 |
| `feuille`, `ligne` sur chaque nœud | Seulement sur `Produit`, `Regle`, `AccordCadre` | C8 |
| Unicité sur 5 concepts | Ajout de `AccordCadre.accord_id`, `SourceCatalogue.texte`, `SourceReglementaire.texte` (8 contraintes) | C8 |
| Totaux : 68 nœuds, 85 arêtes | 67 nœuds, 106 arêtes | C1, C2, C5 |
| `Devis`, `LigneDevis`, `Chantier` : simples noms en phase 2 | Schéma défini avec `Client` et `Ouvrage` : 5 concepts, 6 relations, 5 questions. 415 nœuds et 602 arêtes attendus, en plus du référentiel. Écarté au vote (1 juge sur 3), ajouté le 2026-12-16 sur décision de Hoa, après lecture des fichiers de devis. | C4 |
| C4 proposait `LigneDevis` → `Produit` | `LigneDevis` → `Ouvrage` → `Produit`, car les devis ne citent aucune référence du classeur | C4 |
| Points forts D1 à D5 (principes, règle Sw, tableau des règles, anomalies, hypothèses numérotées) | Conservés (§0 en-tête, §3, §5) | D1 à D5 |
| Aucun « sinon » : rien n'est dit quand une condition est fausse ou inconnue | §3.6 : trois résultats (vrai, faux, inconnu), ordre des règles de TVA, « sinon » pour les majorations et les accords | Demande de Hoa, 2026-12-16 |
| `Regle.priorite` vide | 1 pour les 20 %, 2 pour les RGE, 3 pour les 10 % | Demande de Hoa, 2026-12-16 |
| TVA-NEUF-AGENC-06 reliée à l'agencement seul, TVA-RENO-STD-05 reliée à rien | Les deux sont reliées aux 7 catégories (+13 `S_APPLIQUE_A`, total 41 ; 119 arêtes au lieu de 106) | Demande de Hoa, 2026-12-16 |
| `logement_plus_2_ans` : `>` ou `>=` à valider | `>=` 2 ans | Décision de Hoa, 2026-12-16 |
| 7 conditions, 10 `EXIGE`, 67 nœuds, 119 arêtes | Condition `usage_habitation` (`local_professionnel` = faux), exigée par les 4 règles RGE et TVA-RENO-STD-05 : 8 conditions, 15 `EXIGE`, 68 nœuds, 124 arêtes. Hypothèse H15. | Décision de Noah, 2026-12-16 |
| Inconnu : aucun taux, demander à Bruno | Phase 1 inchangée. Phase 2 prévue : proposer les couples [condition, règle] possibles (`docs/axe_amelioration.md` §2) | Décision de Noah, 2026-12-16 |
| Q7 : cumul des majorations non défini, deux options présentées à Bruno | Addition des pourcentages (dépose +25 % et étage +15 % = +40 %) | Décision de Noah, 2026-12-17 |
| Majorations : seul le cumul en question (Q7) | Ajout de Q15 (dépose intégrale et agencements) et Q16 (« accès difficile ») | Décision de Noah, 2026-12-16 |
| Source : `data/2-Referentiels-Ateliers-Michel.xlsx` | `data/input_data/2-Referentiels-Ateliers-Michel.xlsx` | Correction du chemin |
| `ontologie.md` (v0.2) et `ontologie_v2.md` côte à côte | Un seul fichier `ontologie.md` (la v2) ; §0, §8 et §9 repris de la v0.2 ; §7 ajouté pour la séparation graphe / SQL | Décision de Noah, 2026-12-16 |
| `Produit.alertes` (liste de textes) | Supprimé : « Sw inconnu » et « mesure au seuil » sont déjà portés par `EVALUE_POUR` (`statut`, `a_la_limite`) ; les alertes sont calculées à la requête par les fonctions d'interrogation | Décision de Noah, 2026-12-16 |

## 7. Périmètre : connaissance dans le graphe, activité dans SQL

Décision de Noah du 2026-12-16 : le graphe ne porte que la connaissance (référentiel, règles, conditions, sources). L'activité (clients, chantiers, devis, lignes de devis, et plus tard factures, interventions, planning, comptabilité) vit dans la base SQL. Les informations d'un chantier n'entrent dans le graphe qu'au moment d'évaluer une règle : elles sont comparées à `Condition.attribut`, `operateur` et `valeur` (§3.2), sans être stockées.

Le schéma C4 (§1.2, §2.2, §3.5, §4.2) a été écrit avant cette décision. Il reste à réaligner avec Hoa :
- `Client`, `Devis`, `LigneDevis` et `Chantier` deviennent des tables SQL ; leur description en §1.2 sert de base au schéma SQL.
- `SATISFAIT` disparaît : les conditions sont évaluées à la requête.
- `Ouvrage` et `CORRESPOND_A` pourraient rester dans le graphe, car c'est du vocabulaire de Bruno rapproché du catalogue. À décider.
- Les questions 11 à 14 (§4.2) deviennent des requêtes SQL ; la question 15 combine SQL (le chantier) et graphe (la règle).
- La trace de la règle appliquée à un devis va dans SQL : voir `docs/axe_amelioration.md` §1.

## 8. Ingestion

Repris de la v0.2. Trois phases, de la plus déterministe à la plus risquée :

1. Référentiel → graphe (ce document). Chargement idempotent avec `MERGE`, rejouable.
2. Tableurs et compta → nettoyage → SQL (voir §7). Clients (17 graphies pour 12 clients réels), dates (4 formats), montants (texte, « € », espaces), statuts (8 graphies, plus les vides), TVA (7 graphies, plus les vides et « ? »), doublons (3 « DOUBLON » explicites, 15 « doublon ? »). Une valeur douteuse est signalée, jamais corrigée en silence. Aucun alias fournisseur n'est fusionné sans validation (Kpro, FenêtrAlu, Menuiz'Ouest, Leroy, Point P, hors référentiel).
3. Non structuré (PDF de devis, scans de factures, notes de chantier) : extraction par LLM ou OCR, puis validation humaine. Plus tard.

Règles d'ingestion : provenance sur chaque nœud, aucune donnée réelle dans le dépôt. La feuille « Feuil3 » du suivi de devis n'est pas ingérée, car elle contient un code de portail.

## 9. Prochaines étapes

1. Écrire `graph/schema.cypher` avec les 8 contraintes d'unicité (§1.1) et `graph/load_graph.py`.
2. Charger le référentiel, puis vérifier les comptages : 14 produits, 7 catégories, 6 fournisseurs, 5 accords, 9 règles, 8 conditions, 10 sources catalogue, 9 sources réglementaires (68 nœuds), 124 arêtes dont 12 `EVALUE_POUR`.
3. Écrire les fonctions d'interrogation qui serviront d'outils à l'agent (§3.6, §4.1).
4. Jeu des 10 questions (§4.1) avec leurs réponses attendues, comparé à un LLM qui reçoit le classeur dans son prompt, comme le demande le kit.
5. Réaligner C4 avec Hoa (§7) et faire valider les hypothèses et questions du §5 par l'atelier.
