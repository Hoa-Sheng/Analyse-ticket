# Contrat d'API : gestion des tickets

> Version 0.2, à relire par Hoa et Noah : pré-devis (§7), précisions sur l'assistant (§6), règles des tickets et des emails en attente (§3 à §5), imports par glisser-déposer (§8), remarques de Noah (§9). Le front (`frontend/src/api/`) et le back (`backend/app/api/routes/`) suivent ce document. Tout changement se fait d'abord ici.

## 1. Règles communes

- Préfixe `/api`, JSON, noms de champs en `snake_case`. Dates au format `2026-12-17`, dates avec heure en ISO 8601 avec fuseau.
- Les montants sont en euros, calculés par le serveur. Le front les affiche et ne les additionne jamais.
- Un ticket vit dans SQL. Le graphe Neo4j n'est lu que pour la connaissance (produits, règles, accords).

### Valeur qui peut manquer

Tout champ noté `Connu<T>` a cette forme. Une valeur inconnue vaut `null`, jamais 0 ni une valeur par défaut.

```json
{ "value": null, "raw": "?", "missing": { "information": "age_logement_ans", "reason": "L'âge du logement n'est pas connu.", "question": "Quel est l'âge du logement, en années ?", "input": "nombre", "choices": [] } }
```

- `raw` : texte d'origine de Bruno, ou `null`.
- `missing` : `null` si la valeur est connue.
- `input` : `choix`, `nombre` ou `texte`. `choices` contient des `{ "label", "value" }` si `input` vaut `choix`.

### Erreurs

Format FastAPI. Les erreurs métier ont un code stable et un message affichable tel quel :

```json
{ "detail": { "code": "email_non_valide", "message": "Cet email n'est pas validé. Relis-le et valide-le avant de l'envoyer." } }
```

| HTTP | Quand |
|---|---|
| 401 | Pas de session (`non_connecte`) ou identifiants faux (`identifiants_invalides`) |
| 404 | Ticket, email ou conversation inconnus (`conversation_inconnue` : expirée ou perdue au redémarrage) |
| 409 | Action interdite dans l'état actuel, ou `version` périmée (`version_perimee`) |
| 422 | Entrée invalide (liste d'erreurs standard de FastAPI) |
| 500 | Erreur imprévue du serveur (`erreur_interne`) : un bug à signaler |
| 502 | Le LLM a répondu, mais sa réponse est inutilisable (`extraction_illisible`) |
| 429 | Quota LLM atteint, avec l'en-tête `Retry-After` et `retry_after_s` dans `detail` |
| 503 | LLM, Neo4j ou SQL injoignable (`llm_indisponible`, `graphe_indisponible`, `base_indisponible`) |

### Versions

Les tickets et les emails portent un entier `version`, augmenté à chaque modification. Toute écriture renvoie la `version` affichée à l'écran. Si elle est périmée, le serveur répond 409 et ne change rien.

## 2. Étapes d'un ticket

| Code | Libellé | Étapes suivantes permises |
|---|---|---|
| `a_clarifier` | À clarifier | toutes les autres |
| `a_faire` | À faire | `en_cours`, `info_manquante`, `refuse` |
| `en_cours` | En cours | `info_manquante`, `a_valider`, `refuse` |
| `info_manquante` | Info manquante | `en_cours`, `refuse` |
| `a_valider` | À valider | `en_cours`, `refuse`, `envoye` (seulement par l'envoi d'un email) |
| `envoye` | Envoyé | `en_cours`, `accepte`, `refuse` |
| `accepte` | Accepté | `en_cours` |
| `refuse` | Refusé | `en_cours` |

Un ticket passe à `envoye` de deux façons seulement : par l'envoi d'un email, ou depuis `a_clarifier`, quand Bruno précise qu'un ancien devis était déjà parti. Dans ce deuxième cas, aucun email n'est envoyé et l'historique le dit.

### Correspondance avec le suivi des devis

| Statut du fichier | Étape | Lignes |
|---|---|---|
| `à refaire` | `a_faire` | 6 |
| `envoyé`, `relancé 2x` | `envoye` | 13 + 9 |
| `signé`, `SIGNE` | `accepte` | 4 + 17 |
| `perdu` | `refuse` | 7 |
| vide, `ok`, `en attente` | `a_clarifier` | 22 + 9 + 8 |

Total : 95 devis, soit les 98 lignes du fichier moins 3 lignes marquées « DOUBLON ». Ces 3 lignes ne deviennent pas des tickets et sont listées dans les données à vérifier. Le statut d'origine reste visible dans `source_status`.

## 3. Application et tableau de bord

### Accès et comptes

Sont publiques : `/api/auth/*`, `GET /api/meta` et `GET /api/sante`. Toutes les autres routes `/api` répondent 401 `non_connecte` sans session. La session est le cookie `session` (HttpOnly, 7 jours, `Secure` en https) posé par la connexion.

| Route | Corps | Réponse |
|---|---|---|
| `POST /api/auth/login` | `{ "login", "password" }` | 200 `{ "login" }` et cookie `session` ; 401 `identifiants_invalides` |
| `POST /api/auth/logout` | aucun | 200 `{}` |
| `GET /api/auth/me` | aucun | 200 `{ "login" }` ; 401 `non_connecte` |

Les comptes sont dans les tables SQL `accounts` et `sessions` (`db/schema.sql`). Côté écran : page `/connexion` et bouton « Se déconnecter ».

### `GET /api/meta`

```json
{ "data_mode": "demo", "email_mode": "simulation", "today": "2026-12-17" }
```

`data_mode` (`demo` ou `reel`) commande le bandeau « Données de démonstration ». `email_mode` vaut `simulation` ou `smtp`.

### `GET /api/dashboard`

| Champ | Contenu |
|---|---|
| `todo` | Actions triées par urgence : `kind` (`email_a_valider`, `devis_a_faire`, `info_manquante`, `relance_en_retard`), `ticket_id`, `email_id` ou `null`, `title`, `detail`, `since_days` ou `null`, `action_label` |
| `figures` | Les trois chiffres clés, dans cet ordre : `key` (`devis_en_cours`, `taux_signature`, `montant_en_attente`), `label`, `value` en `Connu<number>`, `unit` (`devis`, `pct` ou `eur`), `note` ou `null`, `filter` (paramètres de `GET /api/tickets`) |
| `steps` | Nombre de tickets à chaque étape, pour le graphique : `step`, `count`, `filter`. Toujours les huit étapes, dans l'ordre du §2, même à zéro. Leur somme est le nombre total de tickets |
| `revenue_by_month` | Chiffre d'affaires prévisionnel : `items` (`month` au format `2026-11`, `signed` et `awaiting` en euros HT) et `note` ou `null` |
| `upcoming_jobs` | `items` (`week`, `day`, `team`, `client`, `place`, `work`, `planned_hours`) et `empty_reason`, rempli si la liste est vide |
| `data_issues` | `kind` (`doublon`, `date`, `montant`, `tva`, `statut`), `label`, `count`, `filter` |

Les chiffres clés :

- `devis_en_cours` : devis aux étapes `a_faire`, `en_cours`, `info_manquante` et `a_valider`. `note` liste ces étapes.
- `taux_signature` : devis `accepte` sur devis `accepte` ou `refuse`, en %, arrondi à l'unité. `note` donne la base (« 3 signés sur 4 décidés. »). Inconnu, avec sa raison, tant qu'aucun devis n'est signé ni refusé.
- `montant_en_attente` : somme des montants HT des devis `envoye`. Les montants inconnus ne sont pas comptés et `note` dit combien. Inconnu si aucun montant n'est connu.

`revenue_by_month` range les devis `accepte` (`signed`) et `envoye` (`awaiting`) par mois de la **date du devis**, pas de la date d'envoi. Un devis dont le montant ou la date est inconnu n'est compté dans aucun mois : `note` dit combien, et combien de doublons possibles sont comptés. Les mois vont du premier au dernier mois qui a un devis compté, sans trou : un mois sans devis vaut 0. `items` est vide si aucun devis n'est compté.

Une relance est en retard quand un devis est à l'étape `envoye` depuis plus de 10 jours (`docs/fonctionnalites.md`, §4). Sans date d'envoi connue, la date du devis est utilisée et `note` le dit. Une relance envoyée remet le compteur à zéro : le ticket revient dans `todo` 10 jours plus tard. De même, une demande d'information envoyée retire le ticket de `todo` pendant 10 jours, ou jusqu'à ce que Bruno saisisse une réponse. Un ticket apparaît une seule fois dans `todo` : si un email attend ou a échoué, c'est lui l'action. Un devis « À valider » sans email en attente y reste, avec `email_id` à `null`.

## 4. Tickets

### `GET /api/tickets`

Paramètres : `step` (répétable), `client`, `q`, `overdue` (booléen), `issue`, `sort` (`urgence` par défaut, ou `date`), `page` (1), `page_size` (50, 100 au maximum). `q` et `client` ignorent les accents et les majuscules.

Réponse : `{ "items": [TicketResume], "total", "page", "page_size" }`.

`TicketResume` : `id`, `reference`, `client` (`id`, `name`), `city`, `subject`, `step`, `source_status`, `date` (`Connu<date>`), `amount_ht` (`Connu<number>`), `tva_pct` (`Connu<number>`), `overdue_days` (jours sans réponse si le délai de relance est dépassé, sinon `null`), `issues`, `next_action` (`kind`, `label`), `version`.

### `GET /api/tickets/{id}`

`TicketResume`, plus :

| Champ | Contenu |
|---|---|
| `chantier` | `age_logement_ans`, `local_professionnel`, `agencement_mobilier_pur`, `depose_integrale`, `etage_sans_ascenseur`, `hyper_centre_abf`, chacun en `Connu<T>` |
| `lines` | `rank`, `label`, `quantity` ou `null`, `amount_ht` ou `null`, `product_ref` ou `null`, `mapping_status` (`valide`, `a_valider`, `aucun`) |
| `tva` | `rate_pct` (`Connu<number>`), `rule_code`, `mention`, `sources`, `origin` (`fichier` : taux enregistré avec les données ; `calcul` : devis né d'une note de chantier, taux calculé par `regles.py`) |
| `missing_info` | Liste des `missing` à traiter |
| `history` | Du plus récent au plus ancien : `at`, `actor` (`bruno`, `serveur`, `assistant`), `kind`, `text`, `email_id` ou `null` |
| `emails` | Emails du ticket, version courte : `id`, `ticket_id`, `kind`, `status`, `recipient`, `subject`, `version`, `sent_at`, `simulated` |
| `allowed_steps` | Étapes permises maintenant |

Le taux n'est calculé que si le produit est connu avec une correspondance `valide`. Sinon `rate_pct.value` vaut `null`, et le taux écrit dans le fichier reste visible dans `raw`.

### `PATCH /api/tickets/{id}`

```json
{ "version": 3, "step": "en_cours", "chantier": { "age_logement_ans": 12 }, "amount_ht": 1548.72, "note": "Vu avec le client" }
```

Seule `version` est obligatoire. Réponse : le ticket complet. Si l'âge du logement, le local professionnel ou l'agencement change, le taux devient inconnu (« À recalculer ») jusqu'au branchement de `regles.py`. `amount_ht` est un nombre de 0,01 à 10 000 000 ; `null` est ignoré. 409 `etape_interdite` si le passage n'est pas permis. Chaque changement est écrit dans `history`.

Les emails en attente suivent le ticket :
- Si le devis change d'étape et que l'email n'a plus de sens (devis refusé, par exemple), l'email est annulé.
- Si le montant ou la TVA change, la validation est annulée. Un texte que Bruno n'a pas retouché est réécrit ; sinon son texte est gardé et les alertes signalent la différence.
- Une demande d'information est annulée quand toutes les réponses sont connues.

## 5. Emails

| État | Libellé | Suite possible |
|---|---|---|
| `brouillon` | Brouillon | `valide`, `annule` |
| `valide` | Validé | `envoye`, `echec`, `brouillon` (après modification), `annule` |
| `envoye` | Envoyé | aucune |
| `echec` | Échec | `valide` (nouvelle validation sans modification), `brouillon` (après modification), `annule` |
| `annule` | Annulé | aucune |

`Email` : `id`, `ticket_id`, `kind` (`envoi_devis`, `relance`, `demande_info`), `status`, `recipient` ou `null`, `subject`, `body`, `amount_ht` et `tva_pct` en `Connu<number>`, `sources`, `alerts`, `version`, `validated_at`, `sent_at`, `simulated`, `error`.

`alerts` : `level` (`bloquant` ou `attention`), `code`, `text`. Sont bloquants : destinataire absent ou invalide, texte qui contient encore « [à compléter] », et pour `envoi_devis`, montant ou TVA inconnus. Est aussi bloquant un prix écrit dans le texte (devis ou relance), ou un taux de TVA (devis), qui n'est pas celui du ticket.

| Route | Effet | Refus (409) |
|---|---|---|
| `GET /api/emails?status=&ticket_id=` | Liste | |
| `GET /api/emails/{id}` | Détail | |
| `POST /api/emails` `{ ticket_id, kind }` | Crée un brouillon (201), ou renvoie celui du même type qui attend déjà. `envoi_devis` : depuis `en_cours` ou `a_valider`, et le ticket passe à `a_valider`. `relance` : depuis `envoye`. `demande_info` : depuis `a_clarifier`, `a_faire`, `en_cours` ou `info_manquante`. | `etape_interdite` |
| `PATCH /api/emails/{id}` `{ version, recipient?, subject?, body? }` | Modifie. `subject` tient sur une ligne ; ni lui ni `body` ne peuvent être vides. Un email validé redevient `brouillon` et la réponse contient `validation_cancelled: true`. | `email_fige` si envoyé ou annulé |
| `POST /api/emails/{id}/validate` `{ version }` | Valide ce contenu exact | `alerte_bloquante`, `etape_interdite` |
| `POST /api/emails/{id}/send` `{ version, recipient, amount_ht }` | Envoie. `recipient` et `amount_ht` sont ceux que Bruno vient de confirmer. | `email_non_valide`, `confirmation_differente`, `envoi_en_cours`, `etape_interdite` |
| `POST /api/emails/{id}/cancel` `{ version }` | Annule | `email_fige` si envoyé |

Garanties du serveur :
- À la validation, il enregistre une empreinte du destinataire, de l'objet, du corps, du montant et de la TVA. À l'envoi, il la recalcule et refuse si elle diffère.
- Le passage de `valide` à l'envoi est réservé en base en une seule opération. Un deuxième appel pour un email déjà envoyé répond 200 avec le même email et `already_sent: true`, sans nouvel envoi.
- Si l'envoi échoue sans certitude, l'email passe à `echec` et rien n'est renvoyé automatiquement. Un envoi coupé par un arrêt du serveur passe aussi à `echec` au redémarrage.
- Une demande d'information ne pose au client que les questions sur son logement et ses travaux, jamais le prix ni une caractéristique de produit.
- En mode `simulation`, rien ne part : `simulated` vaut `true`, l'historique le dit et l'écran aussi.
- L'assistant peut créer un brouillon. Il n'a pas d'outil pour valider ou envoyer.

## 6. Assistant

### `POST /api/assistant/questions`

```json
{ "question": "Quelle TVA pour une porte d'entrée alu ?", "ticket_id": null, "conversation_id": null }
```

`question` : 1 à 1 000 caractères.

| Champ de la réponse | Contenu |
|---|---|
| `conversation_id` | À renvoyer pour continuer la conversation |
| `status` | `repondu` ou `info_manquante` |
| `answer` | Texte de la réponse |
| `sources` | `label`, `sheet` ou `null`, `row` ou `null`. Le LLM donne à part, par son outil `repondre`, les sources qu'il cite : seules celles qu'un outil a renvoyées sont gardées. S'il n'en cite aucune de valable, toutes celles des outils sont données. `answer` ne contient pas de ligne « Sources ». |
| `missing` | Informations à demander, au format `missing` du §1, avec leurs choix |
| `provider` | Fournisseur LLM utilisé |

Si `sources` est vide, l'écran affiche « Réponse sans source, à vérifier ».

- `status` vaut `info_manquante` quand un outil n'a pas pu conclure faute d'information : `missing` liste alors ce qu'il faut demander, et `answer` pose la question. Bruno répond par une nouvelle question dans la même conversation.
- Les conversations sont gardées 2 heures en mémoire par le serveur, en attendant une table SQL. Après un redémarrage, l'ancien `conversation_id` répond 404 `conversation_inconnue` : l'écran propose de reposer la question.
- `ticket_id` est accepté mais pas encore utilisé : il le sera quand les tickets existeront en SQL.

### `GET /api/sante`

`{ "api": "ok", "graphe": "ok" }`, ou 503 `graphe_indisponible`.

La réponse peut prendre plus d'une minute quand le quota par minute est atteint. L'écran prévient, permet d'annuler et garde la question saisie. Erreurs : 429 `quota_atteint`, 503 `llm_indisponible` ou `graphe_indisponible`.

## 7. Pré-devis

Bruno colle ou dicte ses notes de chantier et obtient une fiche chiffrée en brouillon. Le LLM ne fait que structurer les notes ; le serveur trouve les produits candidats, la TVA, la pose et les montants. Rien n'est enregistré ni envoyé : la validation et le passage en ticket sont à définir (§9). Une note déposée dans l'écran « Importer » devient, elle, un ticket (§8).

### `POST /api/pre-devis`

```json
{ "notes": "visite Gaudin 14/10\nsalon : baie 240 alu, dépose ok\n3 VR élec somfy\nmaison 1978" }
```

`notes` : 1 à 10 000 caractères. Réponse : un `PreDevis`. Erreurs : 429 `quota_atteint`, 502 `extraction_illisible`, 503 `llm_indisponible` ou `graphe_indisponible`.

### `POST /api/pre-devis/recalcul`

Recalcule sans LLM, en quelques millisecondes, quand Bruno choisit un autre produit, répond à une question ou corrige l'extraction.

```json
{ "extraction": { "...": "l'extraction du PreDevis, modifiée si besoin" },
  "choices": { "a3f9c2d1": "KL-BAIE-GALAND-14" },
  "depose_integrale": { "7be04e55": false },
  "sw": { "PVC-FEN-CONF-04": 0.32 } }
```

- `choices` et `depose_integrale` sont indexés par l'`id` de la ligne, et `sw` par référence de produit. `sw` est compris entre 0 et 1, sinon 422. L'`id` est attribué par le serveur et reste le même d'un recalcul à l'autre : une ligne supprimée ou déplacée dans `extraction.items` ne fait pas glisser les réponses sur une autre ligne. Une réponse dont la ligne n'existe plus est ignorée.
- Une réponse sur le chantier (âge, local professionnel, étage, zone ABF) se fait en modifiant `extraction.chantier`, par exemple `"age_logement_ans": 12`. Si la réponse ne vaut que pour certaines lignes, elle se met dans leur `extraction.items[].chantier_override` (par exemple la vitrine du commerce d'un immeuble de logements : `"local_professionnel": true`).
- Pour séparer un ouvrage en deux lignes aux conditions différentes (6 fenêtres côté logements, 2 côté commerce), le front duplique l'item dans `extraction.items`, ajuste les quantités et les `chantier_override` : la ligne copiée reçoit un nouvel `id`.
- Réponse : un `PreDevis`. Une référence qui n'est pas parmi les candidats est ignorée, avec l'alerte `choix_ignore`.

### `PreDevis`

| Champ | Contenu |
|---|---|
| `status`, `validated` | `brouillon` et `false` tant que Bruno n'a pas validé |
| `warning` | Texte à afficher : aucun prix ne part sans validation |
| `generated_at` | Date et heure, ISO 8601 avec fuseau |
| `client` | `Connu<string>` |
| `chantier` | `age_logement_ans`, `local_professionnel`, `etage_sans_ascenseur`, `hyper_centre_abf`, chacun en `Connu<T>`. L'âge est calculé par le serveur depuis l'année de construction, et `raw` le dit (« construit en 1978 ») |
| `notes` | Explications des calculs du serveur, à afficher |
| `lines` | `id` (stable), `rank` (ordre d'affichage), `label` (texte des notes), `room`, `type`, `chantier_override` (conditions propres à la ligne, qui remplacent celles du chantier : usage, étage…), `quantity` (`Connu<number>`), `selected_ref` ou `null`, `selected_by` (`proposition` ou `bruno`), `amount_ht` ou `null`, `candidates` |
| `totals` | `complete`, `amount_ht`, `tva_by_rate` (`rate_pct`, `base_ht`, `amount`), `tva_amount`, `amount_ttc` : `null` tant que `complete` est faux. Une quantité inconnue suffit à le rendre faux. Sinon, `products_ht_without_labour` et `note` expliquent ce qui manque |
| `missing` | Informations à demander, au format `missing` du §1, avec `scope` (`chantier` : à répondre pour tout le chantier ou ligne par ligne ; `line` : par ligne ; `product` : par produit), `lines` (`id` des lignes concernées) et `product_ref` (pour le Sw, qui dépend du produit) |
| `to_clarify`, `off_quote` | Points ambigus des notes, et ce qui ne se chiffre pas (budget, délais, accès) |
| `alerts` | `level` (`bloquant` ou `attention`), `code` (`aucun_produit`, `quantite_inconnue`, `choix_ignore`), `text` |
| `extraction` | `client`, `chantier`, `items` (`id`, `description`, `room`, `type`, `material`, `quantity`, `width_cm`, `height_cm`, `leaves`, `motorisation`, `depose_integrale`, `details`, `chantier_override`), `to_clarify`, `off_quote`. À renvoyer à `/recalcul` |

`type` : `fenetre`, `porte_fenetre`, `baie`, `porte_entree`, `volet_roulant`, `volet_battant`, `agencement` ou `autre`. Un type sans produit au catalogue (`volet_battant`, `autre`) donne une ligne sans candidat et l'alerte bloquante `aucun_produit`.

### Candidat

Chaque ligne liste **tous** les produits du catalogue du bon type, du plus pertinent au moins pertinent. Le premier est proposé par défaut ; Bruno clique sur un autre pour le choisir.

| Champ | Contenu |
|---|---|
| `product_ref`, `label`, `category`, `supplier` | Le produit |
| `score` | Pertinence (matériau, vantaux, motorisation, marque, dimensions) |
| `pros`, `cons` | Textes à afficher : ce qui correspond aux notes, ce qui s'en écarte (dimensions hors standard : « prix à valider »), le moins cher, la TVA la plus basse |
| `conditions` | Textes à afficher : ce qu'il faut pour chaque taux de TVA, dans l'ordre (« TVA 5,5 % si… », « Sinon, TVA 10 % si… »), et l'état de l'accord fournisseur |
| `pricing` | `quantity`, `unit_price_ht`, `products_ht`, `labour_hours_per_unit`, `labour_rate_ht`, `labour_ht`, `amount_ht`, `tva_pct`, `tva_amount`, `amount_ttc`, `complete` |
| `tva` | `status` (`determine`, `inconnu`, `aucune_regle`), `rule_code`, `mention` (à porter sur le devis), `note`, `sources` |
| `labour` | `status` (`determine` ou `inconnu`), `base_hours`, `surcharge_pct` (majorations additionnées : dépose +25 % et étage +15 % donnent +40 %), `note` |
| `missing` | Ce qu'il manque pour chiffrer ce candidat |
| `sources` | `label`, `sheet`, `row` : ligne du catalogue, source catalogue, règle de TVA et texte réglementaire |

Prix HT d'une ligne = (prix de vente de base HT + temps de pose majoré × taux horaire) × quantité. Tout est calculé en décimal exact. Le montant HT de chaque ligne est arrondi **une seule fois** au centime (0,5 vers le haut), et le total HT est la somme des lignes arrondies. La TVA est calculée **une fois par taux**, sur le total HT de ce taux (`tva_by_rate` : `rate_pct`, `base_ht`, `amount`). Le `tva_amount` d'un candidat est indicatif : il sert à comparer les candidats. Les remises fournisseur ne sont pas appliquées tant que Q6 n'est pas tranchée.

## 8. Imports par glisser-déposer

Bruno dépose des fichiers dans l'écran « Importer ». Chaque fichier est envoyé seul, en JSON (pas de `multipart`). Un fichier déjà importé (même contenu) est refusé avec 409 `deja_importe`, qui donne l'`id` existant.

### `POST /api/imports/notes`

```json
{ "filename": "note_01.txt", "text": "visite Gaudin 14/10\nsalon : baie 240 alu..." }
```

Le LLM lit la note comme pour le pré-devis (une requête). Le serveur crée un ticket à l'étape `info_manquante` tant que la note laisse des questions ou des points à clarifier (`a_faire` sinon ; jamais `a_clarifier`, réservé aux devis dont l'étape d'origine est inconnue), daté du jour de l'application, référence `NC-<année>-<n°>`, avec ses lignes (produit proposé : `mapping_status` `a_valider`) et les informations du chantier lues dans la note ; ce qu'elle ne dit pas reste `null`, donc à demander. Le taux de TVA est calculé comme dans le pré-devis et enregistré quand il est connu et le même pour toutes les lignes ; il est recalculé quand Bruno répond à une question du chantier (`PATCH`). Un devis à plusieurs taux, ou dont un produit attend son Sw, garde sa TVA inconnue. Le client est rattaché à un client existant de même nom, sinon créé (« Client à préciser » si la note n'en nomme pas). La note brute est gardée dans `site_notes` ; les points à clarifier et les infos hors devis vont dans l'historique.

Réponse 201 :

```json
{ "ticket_id": 25, "reference": "NC-2026-001", "step": "info_manquante", "client": "Famille Gaudin", "subject": "Baie 240 alu (+ 1 autre)",
  "lines": 2, "lines_priced": 0, "questions": 4, "to_clarify": ["Couleur des volets"] }
```

`text` : 1 à 10 000 caractères. Erreurs : 409 `deja_importe` (avec `ticket_id`), 422, 429 `quota_atteint`, 502 `extraction_illisible`, 503 `llm_indisponible` ou `graphe_indisponible`.

### `POST /api/imports/factures`

```json
{ "filename": "scan_DOC_20260156.jpg", "content_base64": "/9j/4AAQ..." }
```

Image JPEG ou PNG, 8 Mo au plus, lue par l'OCR de l'ingestion (Tesseract, sans LLM) et enregistrée dans `supplier_invoices` et `supplier_invoice_lines`. Les valeurs sont celles lues sur l'image : rien n'est corrigé. `to_check` liste les lectures douteuses ; une quantité déduite du total HT a `quantity_computed: true`. Réponse 201 : une `Facture`.

Erreurs : 409 `deja_importe` (avec `invoice_id`), 415 `format_non_pris_en_charge`, 422 `fichier_illisible`, 503 `ocr_indisponible` (Tesseract absent du serveur).

### `GET /api/imports/factures`

Les factures importées, les plus récentes d'abord.

### `Facture`

| Champ | Contenu |
|---|---|
| `id`, `filename`, `imported_at` | Identifiant, nom du fichier déposé, date d'import |
| `number`, `supplier`, `invoice_date`, `client` | Lus sur la facture ; `invoice_date` en `AAAA-MM-JJ`, `null` si illisible |
| `total_ht`, `tva_pct`, `tva_amount`, `total_ttc` | Montants lus, `null` si illisibles |
| `mention` | Mention ajoutée à la main sur la facture (« PAYÉ »...), sinon `null` |
| `to_check` | Lectures douteuses, en texte ; vide si tout concorde |
| `lines` | `rank`, `product_ref`, `label`, `quantity`, `quantity_raw` (texte lu), `quantity_computed`, `unit_price_ht` |

## 9. Points à confirmer

- Deux devis à l'étape « Envoyé » peuvent être le même (« doublon ? ») : ils comptent tous les deux dans le montant en attente, avec une `note`.
- Les montants du suivi sont lus comme HT (hypothèse H11 de `graph/ontologie.md`).
- Aucune adresse email de client n'existe dans les données : `recipient` vaut `null` jusqu'à la saisie de Bruno.

Remarques de Noah :

- **Une seule TVA par ticket ne suffit pas.** `tva.rate_pct` est au niveau du ticket, mais un même devis peut mêler plusieurs taux : la SCI Tilleuls a des logements (5,5 % ou 10 %) et un local commercial (20 %), et un volet hors seuil RGE passe à 10 % à côté de fenêtres à 5,5 %. Proposition : la TVA par ligne (`lines[].tva`), et au niveau du ticket un récapitulatif `tva_by_rate`, comme dans le pré-devis. Le pré-devis le fait déjà : chaque ligne peut avoir ses propres conditions (`chantier_override`, §7), donc son propre taux.
- **La dépose intégrale se décide par ouvrage, pas par chantier.** Chez Gaudin, il y a dépose pour la baie mais pas forcément pour la fenêtre. Proposition : `depose_integrale` dans `lines[]`, et le retirer de `chantier`. Même remarque, à vérifier, pour `agencement_mobilier_pur`, qui dépend du produit (§3.6 de l'ontologie).
- **Du pré-devis au ticket.** Quand Bruno valide un pré-devis, faut-il créer un ticket à l'étape `a_valider`, avec ses lignes et un brouillon d'email `envoi_devis` ? Il faudrait alors une route, par exemple `POST /api/pre-devis/validation`, qui enregistre en SQL qui a validé, quand, et avec quelle version des règles (`docs/axe_amelioration.md` §1).
- **Le quota du LLM.** L'assistant et le pré-devis attendent eux-mêmes jusqu'à 60 s (`LLM_MAX_WAIT_S`) avant de répondre 429. Une réponse peut donc prendre une minute ou plus, comme le prévoit le §6.
