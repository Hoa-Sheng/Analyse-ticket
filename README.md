# Analyse-ticket

## Accéder au site

L'application en ligne est disponible sur https://analyse-ticket.onrender.com/.

## Lancer l'application

Prérequis : Python 3.12, Node 22 (à partir de 22.13) ou 24 et plus, et Microsoft Edge pour les tests de bout en bout.

```powershell
# Une seule fois
python -m venv env
env\Scripts\python -m pip install -r requirements-dev.txt
cd frontend; npm ci; cd ..
env\Scripts\python db/seed_demo.py                 # crée db/local.db avec 24 tickets inventés
```

Ensuite, double-clique sur `lancer.cmd` : il démarre l'API et l'écran, puis ouvre le navigateur. À la main, il faut **deux** terminaux, un seul ne suffit pas :

```powershell
# Terminal 1 : l'API, sur http://127.0.0.1:8000
env\Scripts\python -m uvicorn app.main:app --app-dir backend

# Terminal 2 : l'écran, sur http://localhost:5173
cd frontend; npm run dev
```

Les données de démonstration sont faites pour le 17/12/2026 : mettre `DEMO_TODAY=2026-12-17` dans `.env`, sinon les retards se décalent. `env\Scripts\python db/seed_demo.py --reset` les remet à zéro.

### Utiliser les données de Bruno

Copier `.env.example` en `.env`, le remplir, puis charger les deux bases une seule fois :

```powershell
env\Scripts\python ingestion/import_sources.py      # lit les fichiers du pack, écrit data/extracted/
env\Scripts\python graph/load_graph.py             # produits et règles, dans Neo4j
env\Scripts\python db/load_activity.py             # devis et planning, dans db/reel.db
```

Pour l'ouvrir sur un téléphone du même Wi-Fi : `npm run dev -- --host`, puis l'adresse « Network » affichée. L'accès demande un compte (voir « Mise en ligne », « Se connecter »).

### Vérifier

```powershell
env\Scripts\python -m pytest backend/tests
env\Scripts\python -m ruff check backend db
cd frontend; npm run typecheck; npm run lint; npm run test; npm run e2e
```

### Configuration

Dans le fichier `.env` à la racine, ou en variables d'environnement, qui passent avant. Relancer l'API après un changement.

| Variable                                  | Rôle                                                                                            | Par défaut    |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------- | ------------- |
| `DATABASE_PATH`                           | Fichier SQLite                                                                                  | `db/local.db` |
| `DATA_MODE`                               | `demo` ou `reel`, commande le bandeau                                                           | `demo`        |
| `EMAIL_MODE`                              | `simulation` : aucun email ne part. `smtp` : refusé au démarrage tant qu'il n'est pas construit | `simulation`  |
| `DEMO_TODAY`                              | Fixe la date du jour, seulement en mode `demo`                                                  | date réelle   |
| `APP_PASSWORD`                            | Mot de passe du compte `bruno`, créé par `db/seed_demo.py` quand la variable est renseignée    | vide          |
| `SMTP_ALLOWED_RECIPIENTS`                 | Exigé par le futur mode `smtp`                                                                  | vide          |

### Limites actuelles

- En mode `demo`, les tickets, les clients et les emails sont inventés. Aucun email ne part, dans aucun mode.
- Les écrans Pré-devis et Assistant ont besoin de Neo4j démarré et d'une clé LLM dans `.env` (voir `.env.example`). Sans eux, le reste de l'application marche et ces deux écrans disent ce qui manque.
- Un pré-devis n'est pas enregistré : il disparaît quand on ferme ou recharge la page.
- TVA des tickets : pour un devis repris des données, c'est le taux enregistré avec elles ; si l'âge du logement, le local professionnel ou l'agencement change, il devient « À recalculer ». Pour un devis créé depuis une note de chantier (« Importer »), le serveur calcule le taux (`regles.py`) et le recalcule quand Bruno répond aux questions du chantier. Il reste inconnu si les lignes ont des taux différents, ou si une fenêtre attend son facteur solaire Sw (absent du catalogue, et pas encore saisissable sur un ticket).
- L'accès demande un compte (table `accounts`). Sur l'hébergement gratuit, la base est recréée à chaque redémarrage (voir « Mise en ligne »).

Les échanges entre l'écran et l'API sont décrits dans `docs/api_contrat.md`.

## Mise en ligne

Hébergement : Render, service web gratuit, à partir du `Dockerfile`. Les réglages sont dans `render.yaml` : sur Render, « New > Blueprint », choisir le dépôt, puis saisir les secrets demandés (`APP_PASSWORD`, `GROQ_API_KEY`, `GROQ_MODEL`, `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` : pour AuraDB, les valeurs du fichier d'identifiants, `NEO4J_USERNAME` allant dans `NEO4J_USER`). Adresse publique : https://analyse-ticket.onrender.com/.

```text
navigateur → FastAPI (sert le site et /api) → SQLite de démo (db/local.db)
                                            → Neo4j AuraDB (produits, règles)
                                            → Groq (LLM)
```

L'image construit le site (`frontend/dist`), installe Tesseract pour lire les factures déposées dans « Importer », puis lance une seule instance de l'API. Au démarrage, `db/seed_demo.py` recrée les 24 tickets inventés et le compte `bruno`.

### Se connecter

- En ligne : compte `bruno`, mot de passe = la variable `APP_PASSWORD` réglée dans Render.
- En local, base existante : `env\Scripts\python db/create_account.py <login>` (demande le mot de passe).
- En local, base de démonstration : mettre `APP_PASSWORD` dans `.env`, puis `env\Scripts\python db/seed_demo.py --reset`.

### Parcours de démonstration

Le minimum attendu est le tableau de bord et un module de connaissance (`docs/fonctionnalites.md`, « Minimum attendu »).

1. Se connecter sur `/connexion`. Le tableau de bord (`/`) liste les actions du jour, les chiffres clés et les chantiers à venir.
2. Ouvrir un chiffre ou une action : la liste **Tickets** (`/tickets`) s'ouvre filtrée. Ouvrir un ticket pour voir son historique.
3. **Emails** (`/emails`) : relire un email en attente. Rien ne part, le mode est `simulation`.
4. **Pré-devis** (`/pre-devis`) : coller des notes de chantier, lire la fiche chiffrée (règle, TVA, accord fournisseur).
5. **Assistant** (`/assistant`) : poser une question au référentiel (par exemple le taux de TVA d'un produit).
6. « Se déconnecter ».

### Limites de l'hébergement gratuit

- Render endort le service après un moment sans visite : la première requête met environ 50 s. L'ouvrir une minute avant la démonstration.
- Neo4j AuraDB Free se met en pause après quelques jours sans activité : le reprendre depuis la console Aura, sinon Pré-devis et Assistant répondent « graphe indisponible ».
- L'offre gratuite de Groq a un quota par minute : une réponse peut être lente ou refusée.
- Les données de démonstration et les sessions sont recréées à chaque redémarrage : les notes et factures importées en ligne sont alors perdues. Une seule instance tourne, car les conversations de l'assistant sont en mémoire.

## Importer les sources de Bruno

Prérequis :

- Python 3.12 (aucun paquet à installer) ;
- [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) 5 dans le `PATH`, pour lire les factures scannées ;
- le pack extrait dans `data/input_data/` (voir `data/input_data/README.md`).

```powershell
python ingestion/import_sources.py                  # écrit un JSON par source dans data/extracted/
python -m unittest discover -s ingestion -v         # vérifie l'import
```

Les valeurs de Bruno sont gardées telles quelles : le nettoyage et le chargement dans Neo4j et SQL viennent après. `data/extracted/` n'est pas versionné, chacun relance le script chez soi.

Le script finit en erreur si un nombre de lignes ne correspond pas, ou si une facture ou un devis contient un champ `a_verifier` non vide.

Les tests marchent aussi sans le pack ni Tesseract : GitHub les lance à chaque push et pull request. Ceux qui lisent les vraies sources sont alors sautés, donc lancer tous les tests chez soi avant de pousser.

Limites : le lecteur de PDF ne convient qu'aux devis du pack, et la lecture des factures n'a été vérifiée que sur ses 6 scans.
