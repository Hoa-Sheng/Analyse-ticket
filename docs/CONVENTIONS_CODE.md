# Conventions de code

> Draft v0.2 : à relire et valider par Hoa et Noah.
> Ce document complète `CONVENTIONS_GIT.md`, qui fait référence pour Git, les pull requests, les secrets et l'usage de Claude Code.
> Les points marqués **[À valider]** sont des propositions ouvertes.

## 1. Organisation du code

Arborescence cible **[À valider]** :

```
Analyse-ticket/
├── backend/                 # API FastAPI
│   ├── app/
│   │   ├── main.py          # Point d'entrée, création de l'app
│   │   ├── config.py        # Lecture des variables d'environnement
│   │   ├── api/
│   │   │   └── routes/      # Un fichier par ressource : devis.py, referentiel.py, dashboard.py
│   │   ├── schemas/         # Modèles Pydantic (entrées/sorties de l'API)
│   │   ├── services/        # Logique métier : pricing.py, llm.py, graph.py, alertes.py
│   │   ├── prompts/         # Prompts LLM versionnés, un fichier par usage
│   │   └── db/              # Connexion et requêtes SQL
│   ├── tests/
│   └── requirements.txt
├── frontend/                # Interface de Bruno (Vue / React / JS natif)
│   └── src/
├── graph/                   # Connaissance métier de Bruno
│   ├── ontologie.md         # Concepts, relations, règles explicitées
│   ├── schema.cypher        # Contraintes et index
│   └── load_graph.py        # Script versionné de chargement
├── db/
│   ├── schema.sql           # Tables, clés, contraintes
│   └── seed.py              # Chargement des référentiels fictifs
├── data/
│   └── input_data/          # Données d'entrée locales (contenu ignoré par Git, voir son README)
├── docs/                    # Conventions, manifestes, guide du projet
├── .env.example             # Liste des variables, sans valeurs
└── README.md
```

## 2. Principes d'architecture

- **Les routes restent fines** : elles valident l'entrée, appellent un service et renvoient la réponse. Toute la logique métier va dans `services/`.
- **Le calcul de prix et de TVA se fait dans le code, jamais par le LLM.** Le LLM extrait, reformule et choisit les outils ; le code calcule.
- **Chaque règle métier a une seule source** : le graphe ou la base. Elle n'est jamais recopiée en dur dans un prompt ou dans le front.
- **Toute réponse issue du référentiel cite sa source** : la règle, l'accord ou le produit utilisé.
- **Un humain reste dans la boucle** : aucun prix ne part chez un client sans validation de Bruno dans l'interface.
- Les prompts sont stockés dans `backend/app/prompts/` et versionnés. Toute modification d'un prompt passe par une PR, comme du code.

## 3. Style de code

| Élément               | Python (backend)    | JavaScript (frontend)               |
|-----------------------|---------------------|-------------------------------------|
| Variables, fonctions  | `snake_case`        | `camelCase`                         |
| Classes, composants   | `PascalCase`        | `PascalCase`                        |
| Constantes            | `UPPER_SNAKE_CASE`  | `UPPER_SNAKE_CASE`                  |
| Fichiers              | `snake_case.py`     | `kebab-case.js` ou `PascalCase.vue` |
| Formatage et lint     | `ruff`              | `prettier` + `eslint`               |

- **Langue [À valider]** : le code et les identifiants sont en anglais, la documentation et l'interface en français. Les termes métier sans équivalent clair (`devis`, `chantier`) peuvent rester en français, à condition d'être cohérents partout.
  - **Validé pour l'API** (Noah, 2026-12-17) : les champs JSON échangés avec le front sont en anglais (`docs/api_contrat.md`), avec les termes métier ci-dessus en français. Le reste (noms dans le code Python) reste à valider.
- Les fonctions Python ont des annotations de type.
- Pas de code mort ni de `print` ou `console.log` de débogage dans une PR.

## 4. API

- Routes REST préfixées par `/api` : `GET /api/produits`, `POST /api/devis/pre-devis`.
- Ressources au pluriel, en minuscules, avec des tirets.
- Les entrées sont validées par des schémas Pydantic, et la documentation OpenAPI (`/docs`) reste à jour.
- Les erreurs suivent le format standard de FastAPI (`{"detail": ...}`) avec le bon code HTTP.

## 5. Données et configuration

- Toute la configuration passe par des variables d'environnement, lues dans `backend/app/config.py`. Les règles sur les secrets sont dans `CONVENTIONS_GIT.md` (section 7).
- `.env.example` liste toutes les variables nécessaires et est mis à jour dès qu'on en ajoute une.
- Les données d'entrée sont déposées en local dans `data/input_data/` en extrayant le pack fourni (voir `data/input_data/README.md`). Leur contenu n'est jamais versionné.
- Le code lit les données d'entrée depuis `data/input_data/` avec des chemins relatifs à la racine du projet, jamais avec des chemins absolus propres à une machine.
- Les scripts de schéma et de chargement (`db/schema.sql`, `graph/*.cypher`, `seed.py`, `load_graph.py`) sont **versionnés** : le kit exige un chargement reproductible.

## 6. Tests

- Priorité aux tests sur ce qui touche au prix : calcul, règles RGE et TVA, application des accords fournisseurs.
- Un jeu de questions de référence (au moins les 10 questions de Bruno demandées par le kit) sert à vérifier les réponses du copilote après chaque changement de prompt ou de graphe.
- Tests backend avec `pytest`, dans `backend/tests/`.

## 7. Définition de « terminé »

Une tâche est terminée quand :
- [ ] le code est fusionné dans `dev` via une PR relue (voir `CONVENTIONS_GIT.md`) ;
- [ ] il fonctionne sur la version déployée, pas seulement en local ;
- [ ] les tests associés passent ;
- [ ] le README est à jour si l'installation, l'architecture ou les limites ont changé.
