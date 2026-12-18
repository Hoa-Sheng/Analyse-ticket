import type { LocationQuery, LocationQueryRaw } from 'vue-router'
import type { Step, TicketFilter } from '@/api/types'
import { STEP_LABELS } from '@/constants/labels'

export const PAGE_SIZE = 20

export interface ListFilters {
  step: Step[]
  client: string
  q: string
  overdue: boolean
  issue: string
  sort: 'urgence' | 'date'
  page: number
}

const first = (value: LocationQuery[string]) => (Array.isArray(value) ? value[0] : value) ?? ''
const all = (value: LocationQuery[string]) =>
  (Array.isArray(value) ? value : [value]).filter((v): v is string => Boolean(v))

/** L'URL est la seule source des filtres : on la lit, on ne la copie pas. */
export function parseFilters(query: LocationQuery): ListFilters {
  const page = Number(first(query.page))
  return {
    step: all(query.step).filter((s): s is Step => s in STEP_LABELS),
    client: first(query.client),
    q: first(query.q),
    overdue: first(query.overdue) === 'true',
    issue: first(query.issue),
    sort: first(query.sort) === 'date' ? 'date' : 'urgence',
    page: Number.isInteger(page) && page > 1 ? page : 1,
  }
}

/** Écrit seulement ce qui s'écarte des valeurs par défaut. */
export function toRouteQuery(f: ListFilters): LocationQueryRaw {
  const query: LocationQueryRaw = {}
  if (f.step.length) query.step = f.step
  if (f.client) query.client = f.client
  if (f.q) query.q = f.q
  if (f.overdue) query.overdue = 'true'
  if (f.issue) query.issue = f.issue
  if (f.sort !== 'urgence') query.sort = f.sort
  if (f.page > 1) query.page = String(f.page)
  return query
}

export function toApiFilter(f: ListFilters): TicketFilter {
  return { ...toRouteQuery(f), page: f.page, page_size: PAGE_SIZE } as TicketFilter
}

/** Filtre venu de l'accueil (paramètres de GET /api/tickets) vers l'URL de la liste. */
export function filterToRouteQuery(filter: TicketFilter): LocationQueryRaw {
  return toRouteQuery(
    parseFilters(
      Object.fromEntries(
        Object.entries(filter).map(([k, v]) => [k, Array.isArray(v) ? v : String(v)]),
      ),
    ),
  )
}
