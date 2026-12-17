# Analyse-ticket

## Lancer l'application

Prérequis : Python 3.12, Node 22 (à partir de 22.13) ou 24 et plus, et Microsoft Edge pour les tests de bout en bout.

```powershell
# Une seule fois
python -m venv env
env\Scripts\python -m pip install -r requirements-dev.txt
cd frontend; npm ci; cd ..
env\Scripts\python db/seed_demo.py                 # crée db/local.db avec 24 tickets inventés

# Terminal 1 : l'API, sur http://127.0.0.1:8000
$env:DEMO_TODAY = "2026-12-17"                      # date des données de démonstration
env\Scripts\python -m uvicorn app.main:app --app-dir backend

# Terminal 2 : l'écran, sur http://localhost:5173
cd frontend; npm run dev
```

`env\Scripts\python db/seed_demo.py --reset` remet les données de démonstration à zéro.

Pour l'ouvrir sur un téléphone du même Wi-Fi : `npm run dev -- --host`, puis l'adresse « Network » affichée. L'application n'a pas encore de mot de passe : à faire seulement sur un réseau de confiance.

### Vérifier

```powershell
env\Scripts\python -m pytest backend/tests
env\Scripts\python -m ruff check backend db
cd frontend; npm run typecheck; npm run lint; npm run test; npm run e2e
```

### Configuration

| Variable                                  | Rôle                                                                                            | Par défaut    |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------- | ------------- |
| `DATABASE_PATH`                           | Fichier SQLite                                                                                  | `db/local.db` |
| `DATA_MODE`                               | `demo` ou `reel`, commande le bandeau                                                           | `demo`        |
| `EMAIL_MODE`                              | `simulation` : aucun email ne part. `smtp` : refusé au démarrage tant qu'il n'est pas construit | `simulation`  |
| `DEMO_TODAY`                              | Fixe la date du jour, seulement en mode `demo`                                                  | date réelle   |
| `SMTP_ALLOWED_RECIPIENTS`, `APP_PASSWORD` | Exigés par le futur mode `smtp`                                                                 | vides         |

### Limites actuelles

- Les tickets, les clients et les emails sont inventés. Aucun email ne part.
- Les écrans Pré-devis et Assistant ont besoin de Neo4j démarré et d'une clé LLM dans `.env` (voir `.env.example`). Sans eux, le reste de l'application marche et ces deux écrans disent ce qui manque.
- Un pré-devis n'est pas enregistré : il disparaît quand on ferme ou recharge la page.
- Le taux de TVA affiché est enregistré avec les données. Si l'âge du logement, le local professionnel ou l'agencement change, il devient « À recalculer » : le calcul (`regles.py`) n'est pas encore branché.
- L'assistant n'est pas encore branché.
- L'accès n'est pas protégé : ne pas mettre en ligne.

Les échanges entre l'écran et l'API sont décrits dans `docs/api_contrat.md`.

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

Limites : le lecteur de PDF ne convient qu'aux devis du pack, et la lecture des factures n'a été vérifiée que sur ses 6 scans.
