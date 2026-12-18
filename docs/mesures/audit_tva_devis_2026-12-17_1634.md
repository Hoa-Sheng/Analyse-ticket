# Audit de la TVA des anciens devis : 2026-12-17 16:34

103 devis lus : 98 lignes du suivi des devis 2026 et 5 devis PDF. Règles du graphe, sans LLM. Hypothèses de chantier essayées : logement de 1 ou 10 ans, habitation ou local professionnel, Sw inconnu, 0,2 ou 0,4. Un ouvrage est rattaché à une catégorie du catalogue, pas à un produit précis (correspondances à valider, ontologie §2.2). « Non prévu » dépend du catalogue et de l'ordre des règles (Q5, à valider par Bruno) : c'est un écart à vérifier, pas une erreur prouvée.

## Synthèse

| Verdict | Devis | Part |
|---|---|---|
| Taux absent | 22 | 21% |
| Ouvrage sans équivalent au catalogue | 20 | 19% |
| Taux non prévu par les règles pour les produits du catalogue | 11 | 11% |
| 5,5 ou 10 % pour un client a priori non résidentiel (mairie) | 3 | 3% |
| Taux possible, mais conditions non écrites dans le devis | 47 | 46% |

- Devis à 5,5 % : 45. Attestation « NON FOURNIE » : 2 ; attestation inconnue (suivi) : 43.
- Devis marqués « doublon » dans le suivi : 18 (gardés, pas fusionnés).
- Même client et même catégorie d'ouvrage avec des taux différents : 31 cas, à vérifier (un client peut avoir plusieurs chantiers, et le Sw distingue deux fenêtres).
- Écart de TTC dans les PDF : D2026-099 (-0.01 €).

Par construction de l'application, le taux est calculé par ces mêmes règles : quand une information manque (âge du logement, usage, Sw), la fiche pose la question au lieu de donner un taux. Aucun des devis ci-dessus ne sortirait avec un taux que les informations du devis ne justifient pas.

## Taux différents pour un même client (à vérifier)

- Copro. Résidence du Lac : Fenêtres PVC à 5.5 %, 10 %
- Copro. Résidence du Lac : Portes d'entrée à 5.5 %, 10 %, 20 %
- M. Drouet : Fenêtres PVC à 10 %, 20 %
- M. Hamon : Fenêtres Bois à 5.5 %, 20 %
- M. Hamon : Fenêtres PVC à 5.5 %, 20 %
- M. Hamon : Portes d'entrée à 5.5 %, 10 %, 20 %
- M. Le Goff : Fenêtres PVC à 5.5 %, 10 %
- M. Rouxel : Baies Vitrées à 5.5 %, 10 %
- M. Rouxel : Fenêtres Bois à 5.5 %, 10 %
- M. Rouxel : Fenêtres PVC à 5.5 %, 10 %, 20 %
- M. Rouxel : Portes d'entrée à 5.5 %, 10 %
- M. Rouxel : Volets Roulants à 5.5 %, 10 %
- M. et Mme Gaudin : Fenêtres PVC à 5.5 %, 10 %
- Mairie de Saint-Sylvain : Baies Vitrées à 10 %, 20 %
- Mairie de Saint-Sylvain : Fenêtres PVC à 5.5 %, 10 %
- Mme Bertrand-Lemoine : Baies Vitrées à 5.5 %, 10 %
- Mme Bertrand-Lemoine : Fenêtres Alu à 5.5 %, 10 %
- Mme Bertrand-Lemoine : Fenêtres Bois à 5.5 %, 10 %
- Mme Bertrand-Lemoine : Fenêtres PVC à 5.5 %, 10 %
- Mme Bertrand-Lemoine : Portes d'entrée à 5.5 %, 10 %
- Mme Bertrand-Lemoine : Volets Roulants à 5.5 %, 10 %
- Mme Chauvin : Baies Vitrées à 5.5 %, 10 %, 20 %
- Mme Chauvin : Fenêtres Bois à 5.5 %, 20 %
- Mme Chauvin : Portes d'entrée à 5.5 %, 10 %
- Mme Nguyen : Fenêtres Alu à 5.5 %, 10 %
- Mme Nguyen : Fenêtres PVC à 5.5 %, 10 %, 20 %
- Mme Nguyen : Portes d'entrée à 5.5 %, 10 %, 20 %
- Mme Pasquier : Baies Vitrées à 5.5 %, 20 %
- Mme Pasquier : Fenêtres Alu à 5.5 %, 10 %
- Mme Pasquier : Fenêtres PVC à 5.5 %, 10 %, 20 %
- Mme Pasquier : Portes d'entrée à 5.5 %, 10 %, 20 %

## Devis sans taux justifiable en l'état

| Source | N° | Client | TVA saisie | Verdict | Constats |
|---|---|---|---|---|---|
| suivi, ligne 3 | D2026-001 | Mme Pasquier | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 4 | D2 | Copro. Résidence du Lac | 20 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 5 | D2026-003 | Mme Bertrand-Lemoine | 10% | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 6 | D4 | Mme Bertrand-Lemoine | 10 | Taux non prévu par les règles pour les produits du catalogue | « Baie coulissante alu 240 » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 9 | 2026/7 | Mme Pasquier |  | Taux absent | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 15 | D2026-013 | M. Hamon | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 17 | 2026/15 | Copro. Résidence du Lac | 10 | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 19 | 2026/17 | Mairie de Saint-Sylvain | 5,5 RGE | 5,5 ou 10 % pour un client a priori non résidentiel (mairie) |  |
| suivi, ligne 23 | D2026-020 | MME PASQUIER |  | Taux absent |  |
| suivi, ligne 25 | D2026-022 | Mairie de Saint-Sylvain | 10 | Taux non prévu par les règles pour les produits du catalogue | « Baie coulissante alu 240 » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 28 | D2026-025 | Copro. Résidence du Lac | ? | Taux absent |  |
| suivi, ligne 29 | D26 | M. Drouet | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 30 | D26 | M. Drouet | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 31 | 2026/27 | M. Rouxel | 10 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 33 | D29 | M. Rouxel | 5,5 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 34 | 2026/30 | M. Hamon | 20 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 36 | D32 | Copro. Résidence du Lac | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 38 | D2026-034 | M. Hamon | ? | Taux absent | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 39 | D2026-034 | M. Hamon | ? | Taux absent | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 40 | D2026-035 | M. Rouxel | 10 | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 42 | D37 | M. Le Goff | ? | Taux absent | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 44 | D39 | M. Hamon |  | Taux absent |  |
| suivi, ligne 45 | D39 | M. Hamon |  | Taux absent |  |
| suivi, ligne 47 | 2026/41 | M. Hamon | 5.5% | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 49 | D2026-042 | M. et Mme Gaudin |  | Taux absent |  |
| suivi, ligne 50 | 2026/43 | Mme Pasquier | 10 | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 51 | D44 | Mairie de Saint-Sylvain | 5.5% | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 52 | D45 | M. et Mme Gaudin |  | Taux absent |  |
| suivi, ligne 53 | D2026-046 | Mme Bertrand-Lemoine |  | Taux absent |  |
| suivi, ligne 54 | D2026-047 | Mairie de Saint-Sylvain | 5,5 | 5,5 ou 10 % pour un client a priori non résidentiel (mairie) |  |
| suivi, ligne 55 | D48 | Copro. Résidence du Lac | ? | Taux absent |  |
| suivi, ligne 60 | D2026-053 | Mairie de Saint-Sylvain | ? | Taux absent |  |
| suivi, ligne 62 | 2026/55 | Mme Pasquier |  | Taux absent |  |
| suivi, ligne 63 | D2026-056 | Copro. Résidence du Lac | 10% | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue; « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 64 | D2026-057 | M. et Mme Gaudin | 10 | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 68 | 2026/60 | Mme Bertrand-Lemoine | 10% | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 69 | 2026/61 | M. Hamon | 10% | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 71 | 2026/63 | M. Drouet | 5,5 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 72 | D2026-064 | M. Drouet |  | Taux absent |  |
| suivi, ligne 73 | D65 | Copro. Résidence du Lac | 5,5 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 74 | D66 | M. Le Goff |  | Taux absent | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 75 | D2026-067 | Mairie de Saint-Sylvain | ? | Taux absent |  |
| suivi, ligne 77 | D2026-069 | Mme Nguyen |  | Taux absent |  |
| suivi, ligne 81 | D73 | Mme Chauvin | 10 | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %); « Baie coulissante alu 240 » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| suivi, ligne 83 | D2026-075 | Mme Pasquier | ? | Taux absent | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 85 | D2026-077 | M. et Mme Gaudin | 5.5% | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 86 | D2026-078 | M. Drouet | 5,5 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 87 | D79 | Copro. Résidence du Lac | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 88 | D80 | M. Rouxel | ? | Taux absent |  |
| suivi, ligne 89 | D2026-081 | SCI Les Tilleuls | ? | Taux absent |  |
| suivi, ligne 92 | 2026/84 | Copro. Résidence du Lac | 5,5 RGE | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| suivi, ligne 93 | D2026-085 | Mme Bertrand-Lemoine | ? | Taux absent |  |
| suivi, ligne 96 | D2026-088 | Mme Nguyen | 10 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue; « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %) |
| devis_Pasquier_3.pdf | D2026-099 | Mme Bertrand-Lemoine | 5.5 | Ouvrage sans équivalent au catalogue | « Volet battant bois » : rien d'équivalent au catalogue |
| devis_Pasquier_5.pdf | D2026-018 | Mairie de Saint-Sylvain | 10 | 5,5 ou 10 % pour un client a priori non résidentiel (mairie) |  |
| devis_Tilleuls_2.pdf | DV31 | M. Rouxel | 10 | Taux non prévu par les règles pour les produits du catalogue | « Porte d'entrée alu » : 10 % non prévu (possibles : 5.5 %, 20 %); « Baie coulissante alu 240 » : 10 % non prévu (possibles : 5.5 %, 20 %) |
