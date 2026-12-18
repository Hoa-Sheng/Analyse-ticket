# Fonctionnalités du copilote des Ateliers Michel

> Sources : slides de kickoff (`0-Slides-kickoff-MD5.pdf`) et kit pédagogique (`1-Kit-pedagogique-MD5.pdf`).

## Minimum attendu vendredi

Un **module de connaissance** (pré-devis **ou** question au référentiel) et le **tableau de bord**, en ligne et utilisables par Bruno. Les autres modules sont du bonus.

## Prérequis : absorber et nettoyer les données de Bruno

Ce n'est pas un module, mais tous les autres en dépendent. Le copilote doit absorber, nettoyer et relier les données fournies :

| Source                       | Format | Difficulté                                           |
|------------------------------|--------|------------------------------------------------------|
| Suivi des devis              | XLSX   | Dates et montants saisis de dix façons, doublons     |
| Comptabilité                 | CSV    | Export du cabinet, encodé en latin-1, à virgules     |
| Factures fournisseurs        | JPG    | Scans de travers, tachés, à lire par OCR             |
| Anciens devis                | PDF    | Mises en page et TVA incohérentes                    |
| Notes de chantier            | TXT    | Abréviations, mémo vocal transcrit                   |
| Référentiels                 | XLSX   | 14 produits, 9 règles RGE et TVA, 5 accords fournisseurs |

## Fonctionnalités attendues

### 1. Pré-devis

Bruno dicte ou colle ses notes de chantier et obtient une fiche chiffrée, qu'il valide avant envoi.

- Extraction structurée des notes de chantier par le LLM (produits, dimensions, logement, client).
- Détermination, pour chaque ligne, de la règle RGE, du taux de TVA et de l'accord fournisseur applicables.
- Calcul du prix par le code.
- Validation obligatoire par Bruno dans l'interface : aucun prix ne part chez un client sans elle.

### 2. Question au référentiel

Bruno pose une question (« Quelle TVA pour cette fenêtre ? », « Quel fournisseur a un accord actif ? ») et obtient une réponse juste qui **cite sa source**.

> Exemple attendu : « Quelle TVA pour la baie alu des Gaudin ? » → « 5,5 % : Uw 1,2 ≤ 1,30, logement de 1978. Source : règle RGE-FEN-01. »

### 3. Tableau de bord

- Devis en cours
- Taux de signature (taux de transformation)
- Chiffre d'affaires prévisionnel par mois
- Chantiers de la semaine

### 4. Alertes (bonus)

- Accord fournisseur qui expire
- Devis sans réponse depuis 10 jours
- Règle RGE qui change

### 5. Brief du matin (bonus)

Un résumé de la journée : visites, relances, devis à finir.

### 6. Gestion du référentiel (bonus)

Bruno modifie un tarif ou une règle par un formulaire, sans toucher au code.

## Fonctionnalités envisageables

Classées de la plus utile à la moins prioritaire pour la semaine :

1. **Banc d'évaluation des 10 questions** : comparer les réponses du copilote à celles obtenues avec le tableur collé dans un prompt. Le kit demande cette vérification.
2. **Chronomètre du pré-devis** : mesurer le temps que met l'application pour passer des notes de chantier à la fiche chiffrée, à mettre en regard des 75 minutes d'un devis fait à la main.
3. **Audit des anciens devis** : repasser les anciens devis au crible des règles pour détecter les TVA incohérentes.
4. **Traçabilité des validations** : garder qui a validé quel pré-devis, avec quelle version des règles.
5. **Brouillons de relance** : rédiger une relance pour chaque devis sans réponse, que Bruno relit et envoie.
6. **Contrôle des factures fournisseurs** : lire les factures scannées par OCR et vérifier que les prix respectent les accords.
7. **Dictée vocale** : saisir les notes de chantier à la voix pour le pré-devis.

## Livrables de vendredi

- L'**URL publique** de l'application, avec un parcours de démo pour Bruno.
- Le **dépôt GitHub**, avec un README qui explique l'architecture, comment lancer le projet et ses limites connues.
- Une **capsule vidéo** d'environ 10 minutes : une vraie démo depuis l'URL, pas des captures d'écran.
