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
  key: string
  label: string
  value: Known<number>
  unit: 'devis' | 'eur'
  note: string | null
  filter: TicketFilter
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

export interface Dashboard {
  todo: TodoItem[]
  figures: Figure[]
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
