# Chronomètre du pré-devis : protocole

But : comparer le temps passé sur un devis avec l'application aux **75 minutes** que Bruno déclare pour un devis fait à la main (kit pédagogique). Une affirmation sans preuve ne compte pas : seul un temps chronométré entre dans le calcul du gain.

La mesure a deux parties :

| Partie | Ce qu'elle mesure | Comment |
|---|---|---|
| Machine | Notes collées → fiche chiffrée en brouillon (LLM + chiffrage) | `python backend/eval/chrono_pre_devis.py`, rejouable |
| Humaine | Relire la fiche, répondre aux questions, choisir les produits, vérifier, jusqu'à « prêt à valider » | Chronomètre à la main, ce protocole |

## Partie humaine

**Testeur** : un membre de l'équipe joue Bruno. Limite à dire : il connaît l'outil mais pas le métier, et ce n'est pas Bruno.

**Matériel** : les 4 notes de `data/input_data/3-Donnees-Ateliers-Michel-FICTIF/05-Notes-de-chantier/`, l'application (front + API). Tant que l'écran du pré-devis n'est pas prêt : `POST /api/pre-devis` puis `POST /api/pre-devis/recalcul` depuis `/docs`, et noter que l'interface finale changera le temps.

**Pour chaque note** :

1. Ouvrir la note et l'écran du pré-devis. Démarrer le chronomètre au moment de coller les notes.
2. Répondre aux questions de la fiche (`missing`) avec ce que dit la note. Si la note ne le dit pas, choisir la réponse la plus prudente et la noter (Bruno le saurait, le testeur non).
3. Vérifier chaque ligne retenue : produit, quantité, TVA, pose. Corriger si besoin.
4. Arrêter le chronomètre quand les totaux sont complets et que le testeur signerait la fiche.
5. Noter : temps, nombre de corrections, ce qui a fait perdre du temps.

**Référence à la main (facultatif)** : chiffrer une note avec le classeur seul, sans l'application, pour vérifier l'ordre de grandeur des 75 minutes. Le testeur n'est pas Bruno : ce temps n'est qu'un repère.

## Calcul du gain

Gain par devis = 75 min − temps mesuré avec l'application (médiane des 4 notes, parties machine et humaine).
Gain par an = gain par devis × 1 100 devis (chiffre du kit), en heures.

Hypothèses à dire avec le résultat : 75 min et 1 100 devis sont déclarés par Bruno ; les notes du pack sont courtes (240 à 360 caractères) ; le testeur n'est pas Bruno ; le temps de visite du chantier et d'envoi au client n'est compté ni avant ni après.

## Résultats

| Date | Testeur | Note | Temps machine | Temps humain | Total | Corrections | Remarques |
|---|---|---|---|---|---|---|---|
| | | note_01 | | | | | |
| | | note_02 | | | | | |
| | | note_03 | | | | | |
| | | note_04 | | | | | |
