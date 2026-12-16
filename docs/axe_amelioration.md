# Axes d'amélioration

> Sujets identifiés mais pas encore traités. Chaque axe dit ce qui se passe aujourd'hui, ce qu'on vise et ce qu'il reste à décider.

## 1. Traçabilité de la règle appliquée à un devis

**Contexte.** L'ontologie de départ du kit prévoit `(Règle RGE / TVA) -[:S_IMPOSE_AU]-> (Devis)` : on garde quelle règle a fixé le taux de chaque devis. Avec la séparation retenue (le graphe porte la connaissance, SQL porte l'activité), le devis vit dans SQL. Ce lien ne peut donc plus être une arête du graphe.

**Le problème.** Si Bruno modifie une règle plus tard (module « gestion du référentiel »), un ancien devis ne doit pas changer de justification. Stocker seulement le code de la règle ne suffit pas : la règle désignée par ce code peut avoir changé depuis.

**Proposition.** Une table SQL qui relie une ligne de devis à la règle appliquée, avec la valeur au moment de l'application :

| Colonne | Exemple |
|---|---|
| `ligne_devis_id` | `suivi:2026-024#1` |
| `regle_code` | `RGE-BAIE-02` |
| `taux_tva_pct` | 5,5 |
| `majorations` | `MAJ-CHNT-ACCES-08 (+15 %)` |
| `mesure`, `seuil` | 1,40 ; 1,40 |
| `applique_le` | 2026-12-16 |
| `version_referentiel` | date ou numéro du chargement du graphe |

**À décider avec Hoa :**
- le nom et la place de la table dans le schéma SQL ;
- la façon de versionner le référentiel (date de chargement, numéro de version sur chaque `Regle`, ou les deux).

## 2. Proposer des couples [condition, règle] à Bruno quand une information manque

**Aujourd'hui (phase 1).** Quand une règle est « inconnue » parce qu'une information manque (Sw d'une fenêtre, âge du logement, étage…), le copilote s'arrête, dit quelle information manque et attend que Bruno la donne. Il ne propose aucun taux.

**Cible (phase 2).** Le copilote propose les issues possibles sous forme de couples **[condition, règle]**, puis Bruno choisit celle qui correspond à son chantier, ou donne l'information.

| Cas | Information manquante | Propositions [condition → règle] |
|---|---|---|
| KL-FEN-ALU-01, logement de 5 ans | Sw | [Sw ≥ 0,30 → RGE-FEN-01, 5,5 %] ; [Sw < 0,30 → TVA-RENO-STD-05, 10 %] |
| KL-PORTE-ALU-03, âge non donné | âge du logement | [logement ≥ 2 ans → RGE-PORTE-03, 5,5 %] ; [logement < 2 ans → TVA-NEUF-AGENC-06, 20 %] |
| PVC-FEN-CONF-04, usage non précisé | local professionnel ou habitation | [habitation, ≥ 2 ans → RGE-FEN-01 sous réserve du Sw] ; [local professionnel → TVA-NEUF-AGENC-06, 20 %] |

**Principes :**
- Chaque proposition cite la règle, son taux et sa source, comme une réponse normale.
- Les propositions se calculent en parcourant les règles par priorité (`graph/ontologie.md` §3.6) : pour chaque valeur possible de l'information manquante, on note la règle qui s'appliquerait.
- Aucun taux n'est retenu tant que Bruno n'a pas choisi : ce choix reste une validation humaine, comme pour les prix.
- Si plusieurs informations manquent, le nombre de combinaisons augmente vite. On se limite aux combinaisons qui donnent des taux différents, et on demande les informations au-delà de trois propositions.

**À décider :**
- l'affichage des propositions dans l'interface (liste à choix, ou question guidée) ;
- l'enregistrement du choix de Bruno : il devient une information du chantier dans SQL.
