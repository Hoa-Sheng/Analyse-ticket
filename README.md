# Analyse-ticket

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
