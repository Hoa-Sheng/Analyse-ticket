# Données d'entrée

Ce dossier contient les données d'entrée du projet. Son contenu **n'est pas versionné** : seul ce README est suivi par Git. Chaque membre de l'équipe dépose les données en local.

## Comment déposer les données

1. Récupérer l'archive `Pack-Marine-Michel-MD5.zip`.
2. Ouvrir l'archive : elle contient un dossier racine `Pack-Marine-Michel-MD5/`.
3. **Extraire le contenu de ce dossier directement dans `data/input_data/`**, sans recréer le dossier `Pack-Marine-Michel-MD5/`.

C'est tout : aucun renommage ni conversion n'est nécessaire.

> Vérification : le fichier `data/input_data/2-Referentiels-Ateliers-Michel.xlsx` doit exister.
> Si vous voyez `data/input_data/Pack-Marine-Michel-MD5/...`, vous avez extrait le dossier racine : déplacez son contenu d'un niveau vers le haut.

## Arborescence attendue

```
data/input_data/
├── README.md                                  # ce fichier (seul fichier versionné)
├── 0-Slides-kickoff-MD5.pdf
├── 1-Kit-pedagogique-MD5.pdf
├── 1-Kit-pedagogique-MD5.docx
├── 2-Referentiels-Ateliers-Michel.xlsx        # 14 produits, 9 règles RGE/TVA, 5 accords fournisseurs
├── Pitch-contexte-semaine-MD5.pdf
└── 3-Donnees-Ateliers-Michel-FICTIF/
    ├── LISEZ-MOI.txt
    ├── 01-Tableurs-de-Bruno/                  # suivi des devis, planning des poses (.xlsx)
    ├── 02-Comptabilite/                       # export comptable (.csv)
    ├── 03-Factures-fournisseurs-scannees/     # factures scannées (.jpg)
    ├── 04-Devis-anciens/                      # anciens devis (.pdf)
    └── 05-Notes-de-chantier/                  # notes de visite (.txt)
```

Les documents PDF et DOCX (slides, kit, pitch) ne sont pas utilisés par le code. Les déposer ou non ne change rien.

## Rappels

- Toutes ces données sont **fictives**. On n'utilise aucune autre donnée, en particulier avec des offres gratuites de LLM.
- Ne jamais forcer l'ajout de ces fichiers à Git (`git add -f`). Voir `docs/CONVENTIONS_GIT.md`, section 7.
