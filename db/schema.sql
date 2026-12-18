-- Schéma SQLite de l'activité (tickets, emails). La connaissance métier reste dans Neo4j.
-- Types simples (TEXT, INTEGER, REAL) pour rester portable vers PostgreSQL.
-- Booléens : 0 / 1, NULL = inconnu (jamais 0 par défaut).

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    client_id INTEGER NOT NULL REFERENCES clients (id),
    city TEXT,
    subject TEXT NOT NULL,
    step TEXT NOT NULL CHECK (step IN (
        'a_clarifier', 'a_faire', 'en_cours', 'info_manquante',
        'a_valider', 'envoye', 'accepte', 'refuse')),
    source_status TEXT,
    date TEXT,
    date_raw TEXT,
    sent_date TEXT,
    amount_ht REAL,
    amount_raw TEXT,
    tva_raw TEXT,
    duplicate_possible INTEGER NOT NULL DEFAULT 0,
    age_logement_ans INTEGER,
    local_professionnel INTEGER,
    agencement_mobilier_pur INTEGER,
    depose_integrale INTEGER,
    etage_sans_ascenseur INTEGER,
    hyper_centre_abf INTEGER,
    chantier_raw TEXT,
    version INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS ticket_lines (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets (id),
    rank INTEGER NOT NULL,
    label TEXT NOT NULL,
    quantity REAL,
    amount_ht REAL,
    product_ref TEXT,
    mapping_status TEXT NOT NULL CHECK (mapping_status IN ('valide', 'a_valider', 'aucun'))
);

-- Informations manquantes qui ne sont pas des champs du chantier (Sw, produit...).
CREATE TABLE IF NOT EXISTS ticket_missing (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets (id),
    information TEXT NOT NULL,
    reason TEXT NOT NULL,
    question TEXT NOT NULL,
    input TEXT NOT NULL CHECK (input IN ('choix', 'nombre', 'texte')),
    choices TEXT NOT NULL DEFAULT '[]'
);

-- Règle appliquée à un devis, avec sa valeur au moment de l'application
-- (docs/axe_amelioration.md, §1). invalidated_on rempli : la règle n'est plus valable.
CREATE TABLE IF NOT EXISTS applied_rules (
    ticket_id INTEGER PRIMARY KEY REFERENCES tickets (id),
    rule_code TEXT NOT NULL,
    rate_pct REAL NOT NULL,
    mention TEXT,
    source TEXT,
    applied_on TEXT NOT NULL,
    invalidated_on TEXT
);

CREATE TABLE IF NOT EXISTS emails (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets (id),
    kind TEXT NOT NULL CHECK (kind IN ('envoi_devis', 'relance', 'demande_info')),
    status TEXT NOT NULL CHECK (status IN ('brouillon', 'valide', 'envoye', 'echec', 'annule')),
    recipient TEXT,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    amount_ht REAL,
    tva_pct REAL,
    sources TEXT NOT NULL DEFAULT '[]',
    version INTEGER NOT NULL DEFAULT 1,
    validated_at TEXT,
    fingerprint TEXT,
    sending INTEGER NOT NULL DEFAULT 0,
    sent_at TEXT,
    simulated INTEGER NOT NULL DEFAULT 0,
    error TEXT
);

CREATE TABLE IF NOT EXISTS ticket_history (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets (id),
    at TEXT NOT NULL,
    actor TEXT NOT NULL CHECK (actor IN ('bruno', 'serveur', 'assistant')),
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    email_id INTEGER REFERENCES emails (id)
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER REFERENCES tickets (id),
    job_date TEXT NOT NULL,
    team TEXT NOT NULL,
    client TEXT NOT NULL,
    place TEXT NOT NULL,
    work TEXT NOT NULL,
    planned_hours REAL NOT NULL
);

-- Comptes de connexion. Mot de passe haché : "scrypt$<sel hex>$<hash hex>", jamais en clair.
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    login TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

-- Sessions ouvertes. Seule l'empreinte sha256 du jeton est gardée : une copie de la base
-- ne permet pas de se connecter. expires_at : date ISO en UTC.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts (id),
    expires_at TEXT NOT NULL
);

-- Note de chantier déposée dans l'application : le texte brut, et le devis créé à partir d'elle.
-- fingerprint : empreinte du texte, pour ne pas créer deux devis avec la même note.
CREATE TABLE IF NOT EXISTS site_notes (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets (id),
    filename TEXT NOT NULL,
    text TEXT NOT NULL,
    fingerprint TEXT NOT NULL UNIQUE,
    imported_at TEXT NOT NULL
);

-- Facture fournisseur scannée, lue par OCR. Les valeurs sont celles lues sur l'image ;
-- to_check liste les lectures douteuses (JSON), raw_text garde les deux lectures de l'OCR.
CREATE TABLE IF NOT EXISTS supplier_invoices (
    id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    fingerprint TEXT NOT NULL UNIQUE,
    number TEXT,
    supplier TEXT,
    address TEXT,
    invoice_date TEXT,
    client TEXT,
    total_ht REAL,
    tva_pct REAL,
    tva_amount REAL,
    total_ttc REAL,
    mention TEXT,
    to_check TEXT NOT NULL DEFAULT '[]',
    raw_text TEXT NOT NULL DEFAULT '{}',
    imported_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS supplier_invoice_lines (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES supplier_invoices (id),
    rank INTEGER NOT NULL,
    product_ref TEXT,
    label TEXT NOT NULL,
    quantity INTEGER,
    quantity_raw TEXT,
    quantity_computed INTEGER NOT NULL DEFAULT 0,
    unit_price_ht REAL
);

CREATE INDEX IF NOT EXISTS idx_tickets_step ON tickets (step);
CREATE INDEX IF NOT EXISTS idx_emails_ticket ON emails (ticket_id);
CREATE INDEX IF NOT EXISTS idx_history_ticket ON ticket_history (ticket_id);
CREATE INDEX IF NOT EXISTS idx_invoice_lines_invoice ON supplier_invoice_lines (invoice_id);
