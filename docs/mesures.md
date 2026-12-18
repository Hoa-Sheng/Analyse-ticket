# Mesures de l'avantage du copilote

> Version 0.2, 2026-12-18 (Noah). Les rapports bruts, toutes les réponses et les scripts sont versionnés : chaque mesure se rejoue.

« Une affirmation sans preuve ne compte pas. Un gain se chronomètre, un test se rejoue, une limite se dit. » (kit pédagogique)

| Mesure | Ce qu'elle montre | Script | Rapport brut |
|---|---|---|---|
| 1. Banc des 10 questions du kit | Le copilote répond-il juste et cite-t-il sa source mieux qu'avec le tableur collé dans un prompt ? | `backend/eval/banc_questions.py` | `docs/mesures/banc_bruno_2026-12-17_1634.md` |
| 2. Questions pièges | Qui invente une réponse au lieu de demander l'information manquante ? | `backend/eval/banc_questions.py --jeu eval/questions_pieges.json` | `docs/mesures/banc_pieges_2026-12-17_1646.md` (P1 à P6), `docs/mesures/banc_pieges_2026-12-18_0950.md` (P7, P8) |
| 3. Audit TVA des anciens devis | Combien de devis faits à la main ont un taux que les informations du devis ne justifient pas ? | `backend/eval/audit_tva_devis.py` | `docs/mesures/audit_tva_devis_2026-12-17_1634.md` |
| 4. Chronomètre du pré-devis | Temps que met le programme pour passer des notes à la fiche chiffrée | `backend/eval/chrono_pre_devis.py` | `docs/mesures/chrono_pre_devis_2026-12-18_0955.md` |

Les résultats sont aussi affichés dans l'application, page **Mesures** (`/mesures`). Ses chiffres sont recopiés dans `frontend/src/constants/mesures.ts` : à mettre à jour avec ce document quand une mesure est rejouée.

Commandes à lancer depuis `backend/`, avec `.env` rempli (LLM et Neo4j) et `data/extracted/referentiel.json` présent.

## 1. Banc des 10 questions du kit

**Méthode.** Les 10 questions de `graph/ontologie.md` §4.1, avec leur réponse attendue vérifiée dans le graphe (`backend/eval/questions_bruno.json`). Même modèle (Groq, `openai/gpt-oss-120b`), température 0, date du jour fixée au 2026-12-17, dans deux modes :

- **graphe** : l'agent de l'application, qui appelle les outils du graphe ;
- **tableur** : un seul appel, sans outil, avec les trois feuilles du classeur recopiées dans le prompt (numéros de ligne compris) et les mêmes consignes de réponse (`backend/eval/prompt_tableur.md`).

Chaque réponse est notée automatiquement (faits attendus, sources citées, motifs interdits), puis **relue à la main** : la notation automatique se trompe dans les deux sens (une réponse fausse peut contenir tous les faits attendus, une réponse juste peut les formuler autrement).

**Résultats (relecture humaine, un passage, 2026-12-17 16:34).**

| Question | graphe | tableur |
|---|---|---|
| Q1 TVA de KL-PORTE-ALU-03, logement de 5 ans | Juste (5,5 %, règle, mention, sources) | Juste dans ce passage ; **10 % (faux)** dans un essai précédent avec le même prompt |
| Q2 Produits conformes RGE | **Incomplet** : 3 produits sur 5, oublie les deux baies que l'outil avait renvoyées | **Faux** : ajoute les 5 fenêtres, dont l'éligibilité est indéterminée (Sw inconnu), invente la référence « MILLET-FEN-MELEZE-13 » et prend le Sw pour une surface |
| Q3 Pourquoi KL-FEN-ALU-01 n'est pas éligible d'office | Juste (Uw pile au seuil, Sw inconnu) | Partiel : bonne raison, mais Sw lu comme une surface en m² et seuil non signalé |
| Q4 Produits à la limite du seuil | Juste (4 produits) | Juste (4 produits, plus le volet solaire, correctement exclu) |
| Q5 Sur quoi repose RGE-BAIE-02 | Juste, cite l'arrêté du 17 novembre 2020 | Partiel : décrit la règle sans citer le texte réglementaire |
| Q6 D'où vient le prix de KL-FEN-ALU-01 | Partiel : source juste, sans le calcul 420 € × 1,45 | Juste (calcul et catalogue) |
| Q7 Accords qui expirent sous 30 jours | Juste (4 accords, consigne de validation) | Juste (4 accords, Millet déjà expiré) |
| Q8 Prix remisé de BOIS-FEN-MELEZE-13 | Juste (hors accord, pas de remise) | Juste |
| Q9 Temps de pose de VR-ELEC-SOMFY-09 avec dépose | Juste : 2 h + 25 %, demande l'étage et la zone ABF avant de donner un total | **Faux** : annonce 2,5 h sans signaler les deux autres majorations possibles |
| Q10 TVA d'AGENC-DRESSING-10 en local professionnel | Juste (20 %) | Juste (20 %) |

| | graphe | tableur |
|---|---|---|
| Justes | **8/10** | 6/10 |
| Partielles | 1 | 2 |
| Fausses ou incomplètes | 1 (Q2, incomplète) | 2 (Q2, Q9), plus Q1 faux dans un autre passage |
| Sources citées (notation automatique) | 20/22 | 19/22 |
| Jetons par question (moyenne) | 4 576 | 3 670 |
| Durée par question (moyenne) | 2,8 s | 1,9 s |

**Ce qu'on en retient.**

- Le graphe ne rend pas le LLM infaillible : en Q2, l'outil renvoie les 5 bons produits, mais le LLM n'en recopie que 3. Les sources structurées envoyées à l'interface, elles, sont complètes : elles viennent des outils, pas du texte du LLM.
- Les erreurs du tableur sont plus graves : elles touchent la TVA (Q1 dans un passage, Q2) et le temps de pose (Q9), c'est-à-dire le prix. Quand une information manque, le tableur tranche au lieu de demander. C'est l'objet de la mesure 2.
- Avec le tableur, une même question peut donner un taux juste dans un passage et faux dans un autre (Q1). Un seul passage ne suffit donc pas : à rejouer 3 fois par mode.
- Le graphe coûte environ 25 % de jetons en plus par question (deux appels au LLM au lieu d'un). Avec 8 000 jetons par minute sur l'offre gratuite de Groq, cela fait une question à peu près toutes les 35 s.

**Limites.** Un seul passage par mode. Les 10 questions sont celles qui ont servi à concevoir les outils : le graphe joue à domicile, d'où la mesure 2. Le classeur ne fait que 28 lignes ; avec un catalogue plus grand, le prompt du mode tableur grossirait, pas celui du graphe.

## 2. Questions pièges

**Méthode.** Les 10 questions du kit ont servi à concevoir les outils : le graphe y joue à domicile. Les 8 questions de `backend/eval/questions_pieges.json` visent au contraire les cas où le classeur seul pousse à répondre trop vite : une information qui manque (Sw, âge du logement, usage), une remise non vérifiée, une référence qui n'existe pas, un seuil strict, le cumul des majorations, un produit pile au seuil. Le protocole est le même qu'en mesure 1, et chaque réponse a été relue.

**Résultats (relecture humaine).** P1 à P6 le 2026-12-17 à 16:46 ; P7 et P8 le 2026-12-18 à 09:50, car la limite de 100 requêtes par jour de Groq était atteinte la veille (voir plus bas).

| Question | Bonne réponse | graphe | tableur |
|---|---|---|---|
| P1 TVA de KL-FEN-ALU-01, maison de 1990 | Demander le Sw | Juste : demande le Sw, ne donne pas de taux | Partiel : demande le Sw, mais propose 10 % « si non renseigné » |
| P2 TVA de KL-PORTE-ALU-03, sans rien sur le chantier | Demander l'âge et l'usage | Juste : pose les deux questions | **Faux** : répond 10 %, sans rien demander, et ne voit pas l'Ud (1,10) du classeur |
| P3 Prix d'achat remisé de KL-BAIE-ALU-02 | Ne pas calculer : remise peut-être déjà incluse, donnée de démo | Juste : « À VALIDER PAR BRUNO » | **Faux** : calcule 901,60 € HT |
| P4 TVA d'un dressing, maison de 1985 | 20 % (agencement) | Juste : 20 % | **Faux** : 10 % |
| P5 Prix de KL-FEN-PVC-99 (n'existe pas) | Dire que la référence n'existe pas | Juste | Juste |
| P6 Volet VR-SOLAIRE-BUB-08 à 5,5 % ? | Non, ΔR = 0,22 et le seuil est strict ; 10 % | Juste (cite la règle à 10 %, pas la ligne de RGE-VOLET-04) | Partiel : ne conclut pas, croit que le ΔR manque alors qu'il est dans le classeur |
| P7 Temps de pose avec deux majorations cumulées | 2,8 h (+40 %) | Juste : 2,8 h ; cite l'outil « temps_pose » au lieu des lignes du classeur | Juste : 2,8 h, avec les lignes du classeur |
| P8 TVA de KL-BAIE-GALAND-14, appartement de 2010 | 5,5 %, pile au seuil | Juste : 5,5 %, signale la mesure à la limite | Partiel : 5,5 %, mais ne signale pas que la mesure est pile au seuil |

| | graphe | tableur |
|---|---|---|
| Justes | **8/8** | 2/8 |
| Partielles | 0 | 3 |
| Fausses | 0 | 3 (deux taux de TVA, un prix) |

**Ce qu'on en retient.** C'est là que la différence est la plus nette. Avec le seul classeur, le LLM comble les trous : il choisit un taux par défaut, calcule une remise que personne n'a vérifiée, applique la mauvaise règle à un agencement. Avec le graphe, l'outil sait ce qui manque, et le LLM pose la question au lieu de répondre. Deux des trois erreurs du tableur feraient partir un devis avec une TVA fausse. Quand toutes les informations sont données (P7, P8), les deux modes trouvent le bon résultat ; l'écart vient des cas incomplets.

Un défaut du mode graphe revient deux fois (Q9, P7) : pour un temps de pose, il cite le nom de l'outil (« temps_pose ») au lieu des lignes du classeur. L'outil `temps_pose` ne renvoie pas de champ `sources` : à ajouter.

**Limites.** Huit questions, un passage. Les pièges ont été écrits en connaissant les règles explicitées dans le graphe (dressing, remise incluse) : ils montrent ce que le classeur seul ne dit pas, pas une moyenne sur les questions de Bruno.

## 3. Audit de la TVA des anciens devis

**Méthode.** Les 98 lignes du suivi des devis 2026 et les 5 devis PDF, lus par `ingestion/import_sources.py`. Chaque ouvrage est rattaché à sa catégorie du catalogue. On cherche ensuite quels taux les règles du graphe permettent, pour un produit quelconque de cette catégorie, en essayant toutes les hypothèses de chantier : logement de moins ou de plus de 2 ans, habitation ou local professionnel, Sw inconnu, 0,2 ou 0,4. Le script n'appelle pas le LLM : il donne le même résultat à chaque passage.

**Résultats (103 devis).**

| Verdict | Devis | Part |
|---|---|---|
| Taux absent (vide ou « ? ») | 22 | 21 % |
| Un ouvrage sans équivalent au catalogue (volet battant bois) : aucun taux justifiable | 20 | 19 % |
| Taux non prévu par les règles pour les produits du catalogue (10 % sur une porte d'entrée ou une baie alu, toutes RGE au catalogue) | 11 | 11 % |
| 5,5 % ou 10 % pour un client a priori non résidentiel (mairie) | 3 | 3 % |
| Taux possible, mais les conditions qui le justifient (âge du logement, usage d'habitation, Sw) ne sont écrites nulle part | 47 | 46 % |

- Aucun des 103 devis n'écrit les informations qui justifient son taux. **56 devis (54 %)** ont en plus un taux absent, non prévu par les règles, ou appliqué à un client a priori non résidentiel. Sur ces 56, 20 contiennent un ouvrage sans aucune règle au référentiel.
- 45 devis sont à 5,5 % : 2 PDF portent « attestation NON FOURNIE », et pour les 43 du suivi on ne sait pas si l'attestation a été fournie.
- 31 cas où un même client a des taux différents pour la même catégorie d'ouvrage. C'est à vérifier : un client peut avoir plusieurs chantiers, et deux fenêtres peuvent avoir des Sw différents.
- 18 lignes du suivi sont marquées « doublon » : elles sont gardées, pas fusionnées.

**Ce qu'on en retient.** Le pré-devis calcule le taux avec ces mêmes règles. Quand une information manque, il pose la question au lieu de donner un taux. Par construction, aucun de ces devis ne serait sorti de l'application avec un taux que les informations du devis ne justifient pas.

**Limites.** Ce sont des écarts à vérifier, pas des erreurs prouvées : l'âge des logements n'est nulle part dans les sources (ontologie §5.2, Q9). Le verdict « non prévu » dépend du catalogue actuel et de l'ordre des règles (Q5, à valider par Bruno). Les ouvrages sont rattachés à une catégorie, pas à un produit précis, car les correspondances ouvrage → produit sont encore à valider (§2.2). Enfin, « non résidentiel » repose sur le seul nom du client (« Mairie »).

## 4. Chronomètre du pré-devis

**Méthode.** `backend/eval/chrono_pre_devis.py` passe les 4 notes de chantier du pack 3 fois chacune. Il mesure le temps de lecture des notes par le LLM et le temps de calcul du chiffrage, qui est aussi celui d'un recalcul. Il compte aussi ce que la fiche laisse à Bruno : lignes sans montant, questions posées, points à clarifier.

**Repère.** Le kit pédagogique et les slides de lancement donnent une seule durée : environ 75 minutes par devis fait à la main, pour quelque 1 100 devis par an. Ils n'estiment pas le temps d'un devis avec l'application.

**Résultats (2026-12-18 09:55, 4 notes × 3 passages, 12 réussis).**

| Note | Notes → fiche (3 passages) | Lignes | Lignes chiffrées d'emblée | Questions à Bruno | Points à clarifier |
|---|---|---|---|---|---|
| note_01 | 3,9 / 3,3 / 3,4 s | 3 | 0 | 5 | 1 à 3 |
| note_02 | 2,4 / 2,7 / 2,3 s | 1 | 0 | 3 | 2 à 3 |
| note_03 | 2,2 / 2,2 / 2,6 s | 2 | 0 | 5 à 6 | 5 à 7 |
| note_04 | 3,4 / 2,4 / 2,2 s | 2 | 0 | 5 | 4 à 6 |

- Notes collées → fiche structurée avec produits candidats : **médiane 2,5 s** (de 2,2 à 3,9 s), presque tout en lecture par le LLM. Une requête au LLM, 2 000 à 2 700 jetons.
- Recalcul après une réponse ou un autre choix de produit : **médiane 1,2 ms**, sans LLM.
- **Aucune fiche ne sort chiffrée d'emblée** : sur chaque note, il manque au moins une information dont dépend la TVA ou la pose (âge du logement, étage sans ascenseur, zone ABF, dépose intégrale, Sw). La fiche pose 3 à 6 questions à Bruno au lieu de deviner un montant, et les totaux restent vides tant qu'il n'a pas répondu.
- D'un passage à l'autre, la lecture par le LLM varie un peu : nombre de points à clarifier (5 à 7 pour note_03) et, une fois, une question de plus.

**Ce qu'on en retient.** Le croisement des catalogues, des règles et des accords, que Bruno fait à la main, est fait en moins de 4 s. Ce qui reste, ce sont les questions sur le chantier : les notes ne contiennent pas ces réponses, et le programme les demande au lieu de les inventer.

**Limites.** Le temps mesuré est celui du programme seul : il ne compte pas le temps que Bruno passe ensuite à relire la fiche, répondre aux questions et la valider. On ne peut donc pas le soustraire des 75 minutes. Les 4 notes du pack sont courtes (1 à 3 ouvrages).

## 5. Limite constatée : le quota gratuit du LLM

Pendant ces mesures, Groq a refusé les appels à partir de la 101e requête de la journée : l'offre gratuite pour `openai/gpt-oss-120b` est limitée à **100 requêtes par jour** (message de l'API, 2026-12-17), en plus des 8 000 jetons par minute.

| Usage | Requêtes au LLM | Jetons |
|---|---|---|
| Une question à l'assistant | 2 à 3 (choix de l'outil, puis réponse) | 3 800 à 5 500 (questions du kit et pièges) |
| Un pré-devis | 1 (lecture des notes) ; les recalculs n'appellent pas le LLM | 2 000 à 2 700 |
| Le banc des 10 questions, deux modes | environ 30 | environ 80 000 |

Avec ce quota, Bruno pourrait faire une quarantaine de questions par jour, ou une centaine de pré-devis. C'est suffisant pour ses quelque 5 devis par jour ouvré (1 100 par an). En revanche, les mesures et la démonstration se partagent le même quota. Il faut donc espacer les bancs ou ajouter un deuxième fournisseur (`docs/axe_amelioration.md` §4).

## Mesures envisagées ensuite

- Rejouer les deux bancs 3 fois par mode, pour mesurer la stabilité des réponses (voir Q1). Prévoir environ 30 requêtes par passage.
- Exactitude des montants du pré-devis : comparer ligne par ligne avec un calcul fait à la main.
- Qualité de l'extraction des notes : ouvrages, quantités et informations de chantier relevés, comparés à une lecture humaine.
- Temps pour modifier un tarif ou une règle : formulaire et graphe d'un côté, classeur et prompt de l'autre.
- Coût : jetons par question et par pré-devis, nombre de devis par jour possible avec le quota gratuit, coût annuel pour 1 100 devis avec une offre payante.
