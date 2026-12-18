// Types du contrat docs/api_contrat.md. Tout changement se fait d'abord dans le contrat.

export type Step =
  | 'a_clarifier'
  | 'a_faire'
  | 'en_cours'
  | 'info_manquante'
  | 'a_valider'
  | 'envoye'
  | 'accepte'
  | 'refuse'

export type EmailStatus = 'brouillon' | 'valide' | 'envoye' | 'echec' | 'annule'
export type EmailKind = 'envoi_devis' | 'relance' | 'demande_info'

export interface Missing {
  information: string
  reason: string
  question: string
  input: 'choix' | 'nombre' | 'texte'
  choices: { label: string; value: string | number | boolean }[]
}

/** Valeur qui peut manquer : `value` vaut alors null et `missing` dit quoi demander. */
export interface Known<T> {
  value: T | null
  raw: string | null
  missing: Missing | null
}

export interface Session {
  login: string
}

export interface Meta {
  data_mode: 'demo' | 'reel'
  email_mode: 'simulation' | 'smtp'
  today: string
}

export type TicketFilter = Record<string, string | number | boolean | string[]>

export interface TodoItem {
  kind: 'email_a_valider' | 'devis_a_faire' | 'info_manquante' | 'relance_en_retard'
  ticket_id: number
  email_id: number | null
  title: string
  detail: string
  since_days: number | null
  action_label: string
}

export interface Figure {
  key: 'devis_en_cours' | 'taux_signature' | 'montant_en_attente'
  label: string
  value: Known<number>
  unit: 'devis' | 'pct' | 'eur'
  note: string | null
  filter: TicketFilter
}

/** Montants HT d'un mois, rangés par mois de la date du devis. */
export interface MonthRevenue {
  month: string
  signed: number
  awaiting: number
}

export interface UpcomingJob {
  week: number
  day: string
  team: string
  client: string
  place: string
  work: string
  planned_hours: number | null
}

export interface DataIssue {
  kind: 'doublon' | 'date' | 'montant' | 'tva' | 'statut'
  label: string
  count: number
  filter: TicketFilter
}

export interface StepCount {
  step: Step
  count: number
  filter: TicketFilter
}

export interface Dashboard {
  todo: TodoItem[]
  figures: Figure[]
  steps: StepCount[]
  revenue_by_month: { items: MonthRevenue[]; note: string | null }
  upcoming_jobs: { items: UpcomingJob[]; empty_reason: string | null }
  data_issues: DataIssue[]
}

export interface TicketSummary {
  id: number
  reference: string
  client: { id: number; name: string }
  city: string | null
  subject: string
  step: Step
  source_status: string | null
  date: Known<string>
  amount_ht: Known<number>
  tva_pct: Known<number>
  overdue_days: number | null
  issues: string[]
  next_action: { kind: string; label: string } | null
  version: number
}

export interface TicketPage {
  items: TicketSummary[]
  total: number
  page: number
  page_size: number
}

export interface Chantier {
  age_logement_ans: Known<number>
  local_professionnel: Known<boolean>
  agencement_mobilier_pur: Known<boolean>
  depose_integrale: Known<boolean>
  etage_sans_ascenseur: Known<boolean>
  hyper_centre_abf: Known<boolean>
}

export interface DevisLine {
  rank: number
  label: string
  quantity: number | null
  amount_ht: number | null
  product_ref: string | null
  mapping_status: 'valide' | 'a_valider' | 'aucun'
}

export interface HistoryEntry {
  at: string
  actor: 'bruno' | 'serveur' | 'assistant'
  kind: string
  text: string
  email_id: number | null
}

export interface EmailSummary {
  id: number
  ticket_id: number
  kind: EmailKind
  status: EmailStatus
  recipient: string | null
  subject: string
  sent_at: string | null
  simulated: boolean
}

export interface TicketDetail extends TicketSummary {
  chantier: Chantier
  lines: DevisLine[]
  tva: {
    rate_pct: Known<number>
    rule_code: string | null
    mention: string | null
    sources: string[]
    origin: 'calcul' | 'fichier'
  }
  missing_info: Missing[]
  history: HistoryEntry[]
  emails: EmailSummary[]
  allowed_steps: Step[]
}

export interface TicketPatch {
  version: number
  step?: Step
  chantier?: Partial<Record<keyof Chantier, number | boolean | null>>
  amount_ht?: number
  note?: string
}

export interface EmailAlert {
  level: 'bloquant' | 'attention'
  code: string
  text: string
}

export interface Email extends EmailSummary {
  body: string
  amount_ht: Known<number>
  tva_pct: Known<number>
  sources: string[]
  alerts: EmailAlert[]
  version: number
  validated_at: string | null
  error: string | null
  validation_cancelled?: boolean
  already_sent?: boolean
}

// Pré-devis (contrat §7)
export interface Source {
  label: string
  sheet: string | null
  row: number | null
}

export interface PreDevisExtraction {
  client: string | null
  chantier: Record<string, number | boolean | null>
  items: ({ id: string; quantity: number | null } & Record<string, unknown>)[]
  to_clarify: string[]
  off_quote: string[]
}

export interface Candidate {
  product_ref: string
  label: string
  category: string
  supplier: string
  pros: string[]
  cons: string[]
  conditions: string[]
  pricing: {
    products_ht: number
    labour_ht: number | null
    amount_ht: number | null
    tva_pct: number | null
    amount_ttc: number | null
    complete: boolean
  }
  tva: { rule_code: string | null; mention: string | null }
  sources: Source[]
}

export interface PreDevisLine {
  /** Stable d'un recalcul à l'autre, contrairement à `rank`. */
  id: string
  rank: number
  label: string
  room: string | null
  quantity: Known<number>
  selected_ref: string | null
  selected_by: 'proposition' | 'bruno'
  amount_ht: number | null
  candidates: Candidate[]
}

export interface PreDevis {
  warning: string
  client: Known<string>
  notes: string[]
  lines: PreDevisLine[]
  totals: {
    complete: boolean
    amount_ht: number | null
    tva_by_rate: { rate_pct: number; amount: number }[]
    amount_ttc: number | null
    products_ht_without_labour: number | null
  }
  missing: (Missing & { lines: string[]; product_ref: string | null })[]
  to_clarify: string[]
  off_quote: string[]
  alerts: EmailAlert[]
  extraction: PreDevisExtraction
}

export interface PreDevisRecalc {
  extraction: PreDevisExtraction
  choices: Record<string, string>
  depose_integrale: Record<string, boolean>
  sw: Record<string, number>
}

// Assistant (contrat §6)
export interface AssistantReply {
  conversation_id: string
  status: 'repondu' | 'info_manquante'
  answer: string
  sources: Source[]
  missing: Missing[]
  provider: string
}

/** Note de chantier importée : le devis créé (docs/api_contrat.md §8). */
export interface NoteImported {
  ticket_id: number
  reference: string
  step: 'a_faire' | 'info_manquante'
  client: string | null
  subject: string
  lines: number
  lines_priced: number
  questions: number
  to_clarify: string[]
}

export interface SupplierInvoiceLine {
  rank: number
  product_ref: string | null
  label: string
  quantity: number | null
  quantity_raw: string | null
  quantity_computed: boolean
  unit_price_ht: number | null
}

/** Facture fournisseur scannée, telle que lue par l'OCR (docs/api_contrat.md §8). */
export interface SupplierInvoice {
  id: number
  filename: string
  number: string | null
  supplier: string | null
  invoice_date: string | null
  client: string | null
  total_ht: number | null
  tva_pct: number | null
  tva_amount: number | null
  total_ttc: number | null
  mention: string | null
  to_check: string[]
  imported_at: string
  lines: SupplierInvoiceLine[]
}
