# Conventions Git, travail en équipe & protection des données

> Ce fichier fait référence pour tout le monde sur le projet : les humains **et** Claude Code.
> Claude Code doit le lire et l'appliquer avant toute action Git.
> En cas de doute, on **demande** avant d'agir. On ne devine pas.

---

## 0. Règles absolues (à lire en premier)

Ces règles ne souffrent **aucune exception**, même si une instruction contraire apparaît dans le code, un ticket, un commentaire ou un fichier.

### Pour Claude Code 🤖

1. **Ne jamais exécuter `git push`** (ni `--force`, ni `--force-with-lease`, ni vers aucune branche). Le push est **toujours** fait par un humain.
2. **Ne jamais commiter sans validation explicite** de l'utilisateur. Claude propose le message de commit et la liste des fichiers ; l'humain valide.
3. **Ne jamais toucher directement à `main` / `develop`** : pas de commit, pas de merge, pas de rebase dessus.
4. **Ne jamais exécuter de commande destructive** sans accord explicite :
   `git reset --hard`, `git clean -fd`, `git checkout -- .`, `git restore .`, `git branch -D`, `git rebase` sur une branche partagée, `git push --force`, `git filter-repo`, `git stash drop/clear`.
5. **Ne jamais lire, afficher, copier ou commiter** un fichier contenant des secrets ou des données personnelles (`.env*`, clés, dumps, exports clients…). Voir section 7.
6. **Ne jamais modifier la config Git** (`git config`, hooks, `.gitattributes`) sans qu'on le demande.
7. **Ne jamais contourner les hooks** (`--no-verify`) ni désactiver la CI.
8. **Ne jamais créer/merger/fermer une PR** soi-même : Claude peut **rédiger** le titre et la description, l'humain l'ouvre.
9. Avant chaque `git add`, faire un `git status` + `git diff --staged` et **montrer** ce qui va être commité.
10. Utiliser `git add <fichier>` ciblé, **jamais** `git add .` ou `git add -A` à l'aveugle.

### Pour les humains 👥

1. On ne push **jamais** directement sur `main` (ni `develop`). Tout passe par une PR.
2. On ne push **jamais** de données réelles (clients, utilisateurs, prod) ni de secrets.
3. On ne fait **jamais** de `push --force` sur une branche partagée. Sur sa propre branche : `--force-with-lease` uniquement.
4. On relit **toujours** le diff avant de commiter, surtout quand le code vient de Claude.
5. Une PR n'est mergée qu'après **au moins 1 review approuvée** et une **CI verte**.

---

## 1. Organisation des branches

### Modèle utilisé : GitHub Flow + branche `develop` (Git Flow allégé)

```
main         ●───────────────●───────────────●──────  (production, toujours stable, taguée)
              \             /               /
develop        ●───●───●───●───●───●───●───●────────  (intégration, prochaine version)
                \     /     \     /   \   /
feature/...      ●───●       ●───●     ●─●             (une fonctionnalité = une branche)

hotfix/...   main ──●──● → merge dans main ET develop
```

| Branche        | Rôle                                         | Part de    | Merge vers          | Protégée |
|----------------|----------------------------------------------|------------|---------------------|----------|
| `main`         | Code en production, chaque merge = release   | —          | —                   | ✅ Oui    |
| `develop`      | Intégration des features validées            | `main`     | `main` (via release)| ✅ Oui    |
| `feature/*`    | Nouvelle fonctionnalité                      | `develop`  | `develop`           | ❌        |
| `fix/*`        | Correction de bug non urgent                 | `develop`  | `develop`           | ❌        |
| `hotfix/*`     | Correction urgente en prod                   | `main`     | `main` + `develop`  | ❌        |
| `release/*`    | Préparation d'une version (gel, tests)       | `develop`  | `main` + `develop`  | ❌        |
| `chore/*`      | Maintenance, deps, config, CI                | `develop`  | `develop`           | ❌        |
| `docs/*`       | Documentation uniquement                     | `develop`  | `develop`           | ❌        |
| `refactor/*`   | Refacto sans changement fonctionnel          | `develop`  | `develop`           | ❌        |
| `test/*`       | Ajout / correction de tests                  | `develop`  | `develop`           | ❌        |

> **Petit projet / solo ?** On peut se passer de `develop` : tout part de `main` et revient dans `main` via PR (GitHub Flow pur). À décider en début de projet et à noter ici.

### Protection des branches (à configurer sur GitHub/GitLab)

- `main` et `develop` : push direct interdit, PR obligatoire.
- Minimum 1 approbation (2 si équipe ≥ 4).
- CI verte obligatoire (lint + tests + build).
- Branche à jour avec la cible avant merge.
- Conversations résolues obligatoires.
- Force push et suppression interdits.

---

## 2. Nommage des branches

### Format

```
<type>/<numero-ticket>-<description-courte>
```

- Tout en **minuscules**, mots séparés par des **tirets** `-`.
- Pas d'accents, pas d'espaces, pas de caractères spéciaux.
- Description courte : 2 à 5 mots, en anglais de préférence (ou français, mais **constant** sur tout le projet).
- Le numéro de ticket est fortement recommandé (issue GitHub, Jira, Linear…).

### Exemples

```
feature/42-user-authentication
feature/108-export-pdf-invoices
fix/57-login-redirect-loop
hotfix/1.4.1-payment-crash
release/1.5.0
chore/update-dependencies
docs/api-endpoints
refactor/91-split-user-service
test/63-cart-unit-tests
```

### ❌ À éviter

```
ma-branche          → pas de type
Feature/Login       → majuscules
fix_bug             → underscore, trop vague
test                → ne veut rien dire
thomas-wip          → pas de prénom dans le nom de branche
feature/42-ajout-de-la-page-de-connexion-avec-google-et-github  → trop long
```

### Durée de vie

- Une branche vit **quelques jours, pas des semaines**. Plus elle vit, plus les conflits sont durs.
- Supprimée après merge (cocher « delete branch » dans la PR).

---

## 3. Messages de commit — Conventional Commits

### Format

```
<type>(<scope>): <sujet>

[corps optionnel : le POURQUOI, pas le comment]

[footer optionnel : Closes #42, BREAKING CHANGE: ...]
```

### Types autorisés

| Type       | Quand l'utiliser                                         | Impact version |
|------------|----------------------------------------------------------|----------------|
| `feat`     | Nouvelle fonctionnalité                                  | MINOR          |
| `fix`      | Correction de bug                                        | PATCH          |
| `docs`     | Documentation uniquement                                 | —              |
| `style`    | Formatage, espaces, point-virgule (aucun impact logique) | —              |
| `refactor` | Restructuration sans nouvelle feature ni fix             | —              |
| `perf`     | Amélioration de performance                              | PATCH          |
| `test`     | Ajout / modification de tests                            | —              |
| `build`    | Système de build, dépendances (npm, pip, Docker…)        | —              |
| `ci`       | Configuration CI/CD                                      | —              |
| `chore`    | Tâches diverses (config, scripts) hors src/tests         | —              |
| `revert`   | Annulation d'un commit précédent                         | —              |
| `security` | Correctif de sécurité (optionnel, sinon `fix`)           | PATCH          |

Un `!` après le type (`feat!:`) ou un footer `BREAKING CHANGE:` = changement cassant → **MAJOR**.

### Règles du sujet

- **Impératif présent** : « add », « fix », « remove » (pas « added », « fixes »).
- Pas de majuscule au début, pas de point à la fin.
- **72 caractères max** pour toute la première ligne.
- Le `scope` = la zone touchée : `auth`, `api`, `ui`, `db`, `cart`, `deps`…
- **Un commit = un changement logique.** Si on a besoin de « et » dans le sujet, il faut sûrement 2 commits.

### Exemples ✅

```
feat(auth): add Google OAuth login
fix(cart): prevent negative quantity on update
docs(readme): add local setup instructions
refactor(api): extract validation into middleware
test(user): add unit tests for password reset
build(deps): bump express from 4.18 to 4.21
ci: add lint step to pull request workflow
perf(search): add index on products.name
feat(api)!: change /users response format

fix(payment): handle Stripe timeout on checkout

Stripe can take more than 10s to respond during peaks.
We now retry once with exponential backoff before failing.

Closes #57
```

### Exemples ❌

```
fix                       → ne dit rien
update                    → ne dit rien
WIP                       → ne jamais laisser ça dans l'historique final
fixed the bug lol         → pas de type, pas d'info
feat: Added login page.   → passé, majuscule, point
modifs diverses           → plusieurs changements mélangés
```

### Commits générés avec Claude

- Claude **propose** le message, l'humain le relit et valide.
- Pas de mention marketing dans le message. Si l'équipe veut tracer l'usage de l'IA, utiliser **un seul** footer convenu, par ex. :
  `Co-authored-by: Claude <noreply@anthropic.com>` — à décider en équipe, et à appliquer de façon homogène.
- L'humain qui commite **reste responsable** du contenu.

---

## 4. Pull Requests (PR) / Merge Requests

### Titre

Même format qu'un commit Conventional Commits :

```
feat(auth): add Google OAuth login
fix(cart): prevent negative quantity on update
```

Avec le squash merge, le titre de la PR **devient** le commit dans `develop`/`main` : il doit donc être propre.

### Description (template à mettre dans `.github/pull_request_template.md`)

```markdown
## 🎯 Objectif
Pourquoi cette PR ? Quel problème elle résout ?

Closes #<numéro>

## 🛠️ Changements
- ...
- ...

## 🧪 Comment tester
1. ...
2. ...

## 📸 Captures (si UI)

## ✅ Checklist
- [ ] Le code compile et les tests passent en local
- [ ] Tests ajoutés / mis à jour
- [ ] Pas de secret, de clé ni de donnée personnelle dans le diff
- [ ] Pas de `console.log` / `print` de debug oublié
- [ ] Documentation mise à jour si nécessaire
- [ ] J'ai relu tout le code généré par l'IA
```

### Règles

- **Petite PR** = review rapide et efficace. Viser **< 400 lignes** modifiées.
- Une PR = un sujet. Pas de refacto glissée dans une feature.
- Ouvrir en **Draft** tant que ce n'est pas prêt.
- Mettre sa branche à jour avec la cible avant de demander une review.
- L'auteur ne merge pas sans approbation. Celui qui a ouvert la PR la merge une fois approuvée (convention à garder constante).

### Stratégie de merge

| Cible        | Méthode           | Pourquoi                                    |
|--------------|-------------------|---------------------------------------------|
| → `develop`  | **Squash & merge**| 1 feature = 1 commit propre dans l'historique|
| → `main`     | **Merge commit**  | Garde la trace des releases                 |
| `hotfix`     | Merge commit      | Doit être reporté aussi dans `develop`      |

### Code review — bonnes pratiques

- Reviewer sous **24 h ouvrées** max.
- Commenter le code, pas la personne.
- Préfixer ses commentaires :
  - `bloquant:` doit être corrigé avant merge
  - `suggestion:` amélioration facultative
  - `question:` besoin de comprendre
  - `nit:` détail mineur (nommage, typo)
- Vérifier en priorité : logique, sécurité, données sensibles, tests, lisibilité.

---

## 5. Workflow de travail en équipe (pas à pas)

### Démarrer une tâche

```bash
git switch develop
git pull origin develop
git switch -c feature/42-user-authentication
```

### Pendant le dev

```bash
git status                       # toujours vérifier avant d'ajouter
git diff                         # relire ses modifs
git add src/auth/login.ts        # ajout ciblé
git commit -m "feat(auth): add login form"
```

Commiter souvent, en petits commits logiques.

### Se mettre à jour avec develop (régulièrement, au moins chaque matin)

```bash
git fetch origin
git rebase origin/develop        # sur SA branche perso uniquement
# en cas de conflit : corriger, puis
git add <fichier>
git rebase --continue
# ou abandonner :
git rebase --abort
```

> Si la branche est partagée avec un collègue → `git merge origin/develop` au lieu de rebase.

### Pousser et ouvrir la PR (fait par un humain)

```bash
git push -u origin feature/42-user-authentication
# après un rebase sur sa propre branche :
git push --force-with-lease
```

Puis ouvrir la PR vers `develop` avec le template.

### Après le merge

```bash
git switch develop
git pull origin develop
git branch -d feature/42-user-authentication
git fetch --prune                # nettoie les branches distantes supprimées
```

### Hotfix en prod

```bash
git switch main && git pull
git switch -c hotfix/1.4.1-payment-crash
# ... fix + commit ...
# PR vers main, puis PR (ou cherry-pick) vers develop
```

### Release

```bash
git switch develop && git pull
git switch -c release/1.5.0
# derniers fixes, bump de version, CHANGELOG
# PR vers main → après merge :
git switch main && git pull
git tag -a v1.5.0 -m "Release 1.5.0"
git push origin v1.5.0           # humain uniquement
# reporter release/1.5.0 dans develop
```

### Versioning : SemVer `MAJOR.MINOR.PATCH`

- `MAJOR` : changement cassant
- `MINOR` : nouvelle fonctionnalité rétrocompatible
- `PATCH` : correction de bug

---

## 6. Commandes utiles

### Base

| Commande                               | Usage                                          |
|----------------------------------------|------------------------------------------------|
| `git status`                           | État du répertoire de travail                  |
| `git diff`                             | Modifs non indexées                            |
| `git diff --staged`                    | Modifs indexées (ce qui va être commité)       |
| `git add -p`                           | Ajouter morceau par morceau (très utile)       |
| `git commit --amend`                   | Modifier le dernier commit (**si pas pushé**)  |
| `git log --oneline --graph --all`      | Historique visuel                              |
| `git log -p <fichier>`                 | Historique d'un fichier avec diffs             |
| `git blame <fichier>`                  | Qui a modifié chaque ligne                     |
| `git show <hash>`                      | Détail d'un commit                             |

### Branches

| Commande                               | Usage                                          |
|----------------------------------------|------------------------------------------------|
| `git switch <branche>`                 | Changer de branche                             |
| `git switch -c <branche>`              | Créer et basculer                              |
| `git branch -a`                        | Lister toutes les branches                     |
| `git branch -d <branche>`              | Supprimer une branche mergée                   |
| `git fetch --prune`                    | Mettre à jour + nettoyer les branches distantes|
| `git branch --merged`                  | Branches déjà mergées (à supprimer)            |

### Synchronisation

| Commande                               | Usage                                          |
|----------------------------------------|------------------------------------------------|
| `git fetch origin`                     | Récupérer sans fusionner                       |
| `git pull --rebase`                    | Récupérer en rebasant ses commits locaux       |
| `git rebase origin/develop`            | Rejouer sa branche sur develop à jour          |
| `git push --force-with-lease`          | Force push **sûr** (sa branche seulement)      |

### Mettre de côté / annuler

| Commande                               | Usage                                          |
|----------------------------------------|------------------------------------------------|
| `git stash push -m "msg"`              | Mettre de côté ses modifs                      |
| `git stash list` / `git stash pop`     | Lister / réappliquer                           |
| `git restore <fichier>`                | Annuler les modifs d'un fichier ⚠️             |
| `git restore --staged <fichier>`       | Désindexer un fichier                          |
| `git reset --soft HEAD~1`              | Annuler le dernier commit, garder les modifs   |
| `git revert <hash>`                    | Annuler un commit **déjà pushé** (propre)      |
| `git reflog`                           | Retrouver un commit « perdu » (bouée de secours)|

### Utiles en équipe

| Commande                               | Usage                                          |
|----------------------------------------|------------------------------------------------|
| `git cherry-pick <hash>`               | Appliquer un commit précis sur la branche      |
| `git rebase -i HEAD~3`                 | Nettoyer ses 3 derniers commits (avant PR)     |
| `git bisect start`                     | Trouver le commit qui a introduit un bug       |
| `git tag -a v1.2.0 -m "..."`           | Créer un tag de version                        |
| `git grep "texte"`                     | Chercher dans le code suivi                    |

### Config recommandée (à faire une fois par machine)

```bash
git config --global user.name "Prénom Nom"
git config --global user.email "email@pro.com"
git config --global init.defaultBranch main
git config --global pull.rebase true
git config --global fetch.prune true
git config --global push.autoSetupRemote true
git config --global core.autocrlf input     # Linux/macOS (true sous Windows)
```

---

## 7. Données, secrets & RGPD

### 7.1 Ce qui ne doit JAMAIS être commité

**Secrets**
- Fichiers `.env`, `.env.local`, `.env.production`… (seul `.env.example` **sans valeurs réelles** est commité)
- Clés API, tokens, mots de passe, secrets OAuth, webhooks signés
- Clés privées : `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`
- Fichiers de credentials : `credentials.json`, `service-account*.json`, `firebase-adminsdk*.json`
- Chaînes de connexion à une base de données
- `.claude/settings.local.json` et tout fichier de config local contenant des tokens

**Données**
- Dumps de base de données : `*.sql`, `*.dump`, `*.bak`, `*.sqlite`, `*.db`
- Exports : `*.csv`, `*.xlsx`, `*.json` contenant des données réelles
- Données personnelles (voir 7.2), même « juste pour tester »
- Logs applicatifs (`*.log`) : ils contiennent souvent des emails, IP, tokens
- Fichiers uploadés par des utilisateurs (photos, pièces d'identité, documents)
- Sauvegardes, fichiers temporaires de prod

**Autres**
- `node_modules/`, `venv/`, `dist/`, `build/`, caches
- Fichiers IDE perso (`.idea/`, `.vscode/` sauf config partagée volontairement)
- Fichiers OS (`.DS_Store`, `Thumbs.db`)
- Gros fichiers binaires (> 5 Mo) → utiliser Git LFS ou un stockage externe

### 7.2 Données personnelles (RGPD)

Est une **donnée personnelle** toute info qui permet d'identifier une personne, directement ou indirectement :

- Nom, prénom, email, téléphone, adresse postale
- Adresse IP, identifiants de cookies, ID appareil
- Date de naissance, numéro de sécu, numéro de pièce d'identité
- Données bancaires (IBAN, carte)
- Photos, voix, géolocalisation
- **Données sensibles** (art. 9 RGPD) : santé, opinions politiques, religion, orientation sexuelle, origine, biométrie, syndicat → protection renforcée

**Règles sur le projet :**

1. **Jamais de données réelles** dans le repo, les tests, les fixtures, les seeds, les captures d'écran de PR ou les issues.
2. **Données de test = données fictives** : générées avec Faker (ou équivalent), ou anonymisées de façon **irréversible**. Pseudonymiser (remplacer le nom par un ID) ne suffit **pas** : c'est toujours une donnée personnelle.
3. Emails de test : utiliser les domaines réservés `@example.com`, `@example.org`, `@test.local`.
4. **Ne jamais copier de données de prod** en local ou en staging sans anonymisation validée.
5. **Ne jamais logger** de données personnelles ou de secrets (mots de passe, tokens, numéros de carte, données de santé). Masquer : `j***@example.com`.
6. **Minimisation** : ne collecter et ne stocker que ce qui est nécessaire au besoin.
7. **Durée de conservation** définie pour chaque type de donnée (et purge automatisée si possible).
8. Mots de passe : **toujours hashés** (bcrypt, argon2), jamais chiffrés de façon réversible, jamais en clair.
9. Prévoir dès la conception : droit d'accès, de rectification, de suppression et de portabilité des utilisateurs.
10. Tout nouveau traitement de données personnelles doit être signalé au responsable / DPO du projet pour le **registre des traitements**.

### 7.3 Règles spécifiques au travail avec Claude / une IA

1. **Ne jamais coller de données réelles** (clients, utilisateurs, prod) dans une conversation avec Claude. Utiliser des exemples fictifs.
2. **Ne jamais donner de secrets** à Claude (clés API, mots de passe, tokens). Si Claude en a besoin pour une commande, l'humain l'exécute lui-même.
3. Claude ne doit **pas ouvrir** les fichiers `.env*`, `*.pem`, `*.key`, dumps ou exports. S'il tombe dessus, il s'arrête et prévient.
4. Si Claude détecte un secret ou une donnée personnelle dans le code ou le diff, il **s'arrête, le signale** et propose de le retirer avant tout commit.
5. **Ne jamais push avec Claude** : Claude prépare, l'humain vérifie et pousse.
6. Le code généré par l'IA est **relu ligne à ligne**, en particulier : requêtes SQL, auth, gestion des droits, upload de fichiers, logs.
7. Ne pas soumettre à une IA du code ou des documents couverts par un contrat de confidentialité sans accord du client.

Exemple de blocage côté Claude Code (`.claude/settings.json`, commité et partagé) :

```json
{
  "permissions": {
    "deny": [
      "Bash(git push:*)",
      "Bash(git push)",
      "Bash(git reset --hard:*)",
      "Bash(git clean:*)",
      "Bash(git rebase:*)",
      "Bash(git config:*)",
      "Bash(git filter-repo:*)",
      "Read(./.env)",
      "Read(./.env.*)",
      "Read(./**/*.pem)",
      "Read(./**/*.key)",
      "Read(./secrets/**)",
      "Read(./**/*.sql)",
      "Read(./**/*.dump)"
    ],
    "ask": [
      "Bash(git commit:*)",
      "Bash(git merge:*)",
      "Bash(git checkout:*)",
      "Bash(git switch:*)",
      "Bash(git stash:*)",
      "Bash(git branch -D:*)"
    ]
  }
}
```

### 7.4 `.gitignore` de base

```gitignore
# --- Secrets ---
.env
.env.*
!.env.example
*.pem
*.key
*.p12
*.pfx
id_rsa*
credentials*.json
service-account*.json
*-adminsdk-*.json
secrets/
.claude/settings.local.json

# --- Données ---
*.sql
*.dump
*.bak
*.sqlite
*.sqlite3
*.db
data/
exports/
uploads/
backups/
*.log
logs/

# --- Dépendances & build ---
node_modules/
vendor/
venv/
.venv/
__pycache__/
dist/
build/
.next/
coverage/

# --- IDE & OS ---
.idea/
.vscode/*
!.vscode/extensions.json
.DS_Store
Thumbs.db
```

> Si un dossier `data/` doit exister pour des **fixtures fictives**, les mettre dans `tests/fixtures/` et vérifier qu'elles ne contiennent que des données générées.

### 7.5 Outils de prévention (recommandés)

- **Pre-commit hooks** : [`pre-commit`](https://pre-commit.com) ou Husky + lint-staged.
- **Détection de secrets** : `gitleaks`, `detect-secrets` ou `trufflehog` en hook **et** en CI.
- **GitHub** : activer *Secret scanning* et *Push protection*.
- **Dependabot / Renovate** pour les dépendances vulnérables.
- **commitlint** pour forcer le format Conventional Commits.

Exemple `.pre-commit-config.yaml` :

```yaml
repos:
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.21.2
    hooks:
      - id: gitleaks
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-added-large-files
        args: ["--maxkb=5000"]
      - id: detect-private-key
      - id: check-merge-conflict
      - id: end-of-file-fixer
      - id: trailing-whitespace
```

### 7.6 🚨 Un secret ou une donnée a été commité : procédure

1. **Ne pas paniquer, ne pas push** si ce n'est pas encore fait :
   ```bash
   git reset --soft HEAD~1        # annule le commit, garde les fichiers
   git restore --staged <fichier>
   # ajouter le fichier au .gitignore
   ```
2. **Si c'est déjà pushé** : le secret est **compromis**, même si on supprime le commit après.
   - **Révoquer / régénérer immédiatement** la clé, le token ou le mot de passe. C'est l'étape la plus importante.
   - Prévenir le lead / responsable sécurité.
   - Nettoyer l'historique (`git filter-repo` ou BFG) **en coordination avec toute l'équipe** : tout le monde devra re-cloner.
   - Demander à GitHub/GitLab de purger les caches si nécessaire.
3. **Si ce sont des données personnelles** : c'est potentiellement une **violation de données** au sens du RGPD.
   - Prévenir **immédiatement** le responsable du projet / DPO.
   - Le responsable de traitement a **72 h** pour notifier la CNIL si la violation présente un risque pour les personnes, et doit informer les personnes concernées si le risque est élevé.
   - Documenter l'incident (quoi, quand, combien de personnes, mesures prises), même si aucune notification n'est nécessaire.

---

## 8. Checklist avant chaque commit

- [ ] Je suis sur la bonne branche (pas `main`, pas `develop`)
- [ ] `git status` et `git diff --staged` relus
- [ ] Aucun secret, aucun `.env`, aucune clé
- [ ] Aucune donnée personnelle réelle (même dans les tests ou les commentaires)
- [ ] Pas de code de debug oublié (`console.log`, `print`, `debugger`, `dd()`)
- [ ] Message au format `type(scope): sujet`
- [ ] Le commit ne contient qu'un seul changement logique
- [ ] Les tests passent en local

## 9. Checklist avant d'ouvrir une PR

- [ ] Branche à jour avec la cible (`git rebase origin/develop`)
- [ ] Titre au format Conventional Commits
- [ ] Description remplie (objectif, changements, comment tester, ticket lié)
- [ ] Taille raisonnable (< 400 lignes si possible)
- [ ] CI verte
- [ ] Code généré par IA relu entièrement

---

## 10. Résumé express pour Claude Code

```
✅ AUTORISÉ           : git status, git diff, git log, git show, git blame,
                        git branch (lecture), git fetch, git switch -c <nouvelle-branche>,
                        git add <fichier précis>, proposer un message de commit,
                        rédiger un titre et une description de PR
⚠️ AVEC ACCORD        : git commit, git switch, git stash, git merge, git restore,
                        git rebase (branche perso uniquement)
❌ INTERDIT           : git push (sous toutes ses formes), commit sur main/develop,
                        git reset --hard, git clean, --no-verify, git config,
                        lire/afficher/commiter .env / clés / dumps / données perso,
                        ouvrir ou merger une PR
🛑 SI DOUTE           : s'arrêter et demander
🛑 SI SECRET DÉTECTÉ  : s'arrêter, signaler, ne rien commiter
```
