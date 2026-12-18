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

## 3. Historique des conversations de l'assistant

**Aujourd'hui.** `POST /api/assistant/questions` garde en mémoire tout l'historique d'une conversation, y compris les échanges avec les outils du graphe (`backend/app/services/assistant.py`). Chaque question renvoie ensuite tout cet historique au LLM.

**Le problème.** L'historique grossit vite. Une question simple ajoute environ 3 000 caractères de résultats d'outils, alors que le prompt et la description des outils pèsent déjà environ 6 600 caractères. Groq en offre gratuite accepte 8 000 tokens par minute pour `openai/gpt-oss-120b`. Après quelques échanges, la requête dépasse cette limite : Groq la refuse (probablement HTTP 413 « Request too large »). Cette erreur n'est pas réessayée et devient un 503 « aucun LLM ne répond », trompeur et définitif pour cette conversation. Ce cas n'a pas encore été reproduit : c'est une estimation.

**Proposition.**
- Ne garder que les questions de Bruno et les réponses finales, et jeter les échanges avec les outils : le LLM rappellera les outils si besoin.
- Limiter l'historique aux N derniers échanges (par exemple 6).
- Traduire « requête trop grande » en une erreur claire : « conversation trop longue, commence-en une nouvelle ».

**À décider :**
- le nombre d'échanges gardés ;
- l'enregistrement des conversations en SQL, au lieu de la mémoire du serveur, qui les perd à chaque redémarrage.

## 4. Fournisseurs de LLM supplémentaires

**Aujourd'hui.** Le client (`backend/app/services/llm.py`) sait appeler plusieurs fournisseurs dans l'ordre de `LLM_PROVIDERS` et passer au suivant quand l'un ne répond plus. Seul Groq est configuré. Quand son quota est atteint, l'API attend jusqu'à 60 s par appel au LLM (`LLM_MAX_WAIT_S`), et une question de l'assistant peut en faire plusieurs : une réponse peut prendre plus d'une minute.

**Proposition.** Ajouter au moins un second fournisseur, par exemple Mistral ou Gemini, qui ont une offre gratuite et une API compatible : une clé et un modèle dans `.env` suffisent (`MISTRAL_API_KEY`, `MISTRAL_MODEL`, puis `LLM_PROVIDERS=groq,mistral`).

**Le problème à régler d'abord : changer de fournisseur au milieu d'une conversation.** L'historique contient les identifiants des appels d'outils au format du premier fournisseur. Mistral impose son propre format (9 caractères alphanumériques) et peut refuser un historique produit par Groq. La bascule marche donc pour une nouvelle question, mais pas forcément au milieu d'une conversation qui a utilisé des outils. Pistes :
- réécrire les identifiants d'appels d'outils dans un format accepté par tous avant chaque appel ;
- ou, avec l'axe 3, ne pas garder les échanges avec les outils dans l'historique, ce qui supprime le problème.

**À décider :**
- quel second fournisseur, et quel modèle (il doit savoir appeler des outils et répondre en JSON) ;
- tester l'assistant et le pré-devis sur ce modèle avant de l'ajouter : la qualité des réponses change d'un modèle à l'autre.

## 5. Réessayer les erreurs ponctuelles du LLM

**Aujourd'hui.** Une erreur HTTP 400 n'est jamais réessayée : le client passe au fournisseur suivant, et s'il n'y en a pas, l'API répond 503 `llm_indisponible`.

**Le problème.** Certaines erreurs 400 sont ponctuelles. Avec `openai/gpt-oss-120b`, Groq répond parfois 400 `tool_use_failed` quand le modèle produit un appel d'outil mal formé. La même question, reposée, réussit en général. Bruno voit pourtant « aucun LLM ne répond ».

**Proposition.** Réessayer une fois le même fournisseur sur ces erreurs-là (`tool_use_failed`, `json_validate_failed`), puis passer au suivant. Les autres erreurs 400 (requête invalide) ne sont pas réessayées.

**À décider :** la liste des codes d'erreur considérés comme ponctuels, à compléter avec ce qu'on observera pendant les tests.

## 6. Revérifier la règle d'arrondi des montants

**Aujourd'hui (décision de Noah, 2026-12-17).** Le pré-devis (`backend/app/services/pre_devis.py`) calcule tout en décimal exact, sans arrondi intermédiaire :
- le montant HT de chaque ligne, (prix de vente base HT + temps de pose majoré × taux horaire) × quantité, est arrondi une seule fois au centime, 0,5 vers le haut ;
- le total HT est la somme des lignes arrondies, donc il correspond à ce qu'affiche le devis ;
- la TVA est calculée une fois par taux, sur le total HT de ce taux.

Avant, le coût de pose était arrondi par unité puis multiplié par la quantité, et la TVA arrondie ligne par ligne : 309,39 € de pose au lieu de 309,38 € pour 3 volets solaires.

**À revérifier :**
- que cette règle convient à Bruno et à son comptable, et qu'elle est celle de son logiciel de facturation actuel (sinon, un devis et sa facture différeraient d'un centime) ;
- l'arrondi au demi supérieur (0,5 vers le haut) plutôt qu'au pair ;
- le temps de pose affiché (2 décimales) : refaire le calcul à la main à partir de ce temps arrondi peut donner quelques centimes d'écart avec le montant ;
- les tickets de Hoa (§4 du contrat) doivent suivre la même règle que le pré-devis.
