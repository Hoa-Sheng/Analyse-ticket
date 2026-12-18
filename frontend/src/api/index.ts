import { request } from './client'
import type {
  AssistantReply,
  Dashboard,
  Email,
  EmailKind,
  EmailStatus,
  EmailSummary,
  Meta,
  NoteImported,
  PreDevis,
  PreDevisRecalc,
  Session,
  SupplierInvoice,
  TicketDetail,
  TicketFilter,
  TicketPage,
  TicketPatch,
} from './types'

export { ApiError } from './client'
export * from './types'

export function toQuery(filter: TicketFilter): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filter)) {
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item !== '') params.append(key, String(item))
    }
  }
  const query = params.toString()
  return query ? `?${query}` : ''
}

export const login = (login: string, password: string) =>
  request<Session>('/auth/login', { method: 'POST', body: { login, password } })
export const logout = () => request<Record<string, never>>('/auth/logout', { method: 'POST' })

export const getMeta = () => request<Meta>('/meta')
export const getDashboard = (signal?: AbortSignal) => request<Dashboard>('/dashboard', { signal })

export const getTickets = (filter: TicketFilter, signal?: AbortSignal) =>
  request<TicketPage>(`/tickets${toQuery(filter)}`, { signal })
export const getTicket = (id: number, signal?: AbortSignal) =>
  request<TicketDetail>(`/tickets/${id}`, { signal })
export const patchTicket = (id: number, patch: TicketPatch) =>
  request<TicketDetail>(`/tickets/${id}`, { method: 'PATCH', body: patch })

export const getEmails = (filter: { status?: EmailStatus; ticket_id?: number } = {}) =>
  request<EmailSummary[]>(`/emails${toQuery(filter as TicketFilter)}`)
export const getEmail = (id: number, signal?: AbortSignal) =>
  request<Email>(`/emails/${id}`, { signal })
export const createEmail = (ticketId: number, kind: EmailKind) =>
  request<Email>('/emails', { method: 'POST', body: { ticket_id: ticketId, kind } })
export const patchEmail = (
  id: number,
  patch: { version: number; recipient?: string; subject?: string; body?: string },
) => request<Email>(`/emails/${id}`, { method: 'PATCH', body: patch })
export const validateEmail = (id: number, version: number) =>
  request<Email>(`/emails/${id}/validate`, { method: 'POST', body: { version } })
export const sendEmail = (
  id: number,
  confirmed: { version: number; recipient: string; amount_ht: number | null },
) => request<Email>(`/emails/${id}/send`, { method: 'POST', body: confirmed })
export const cancelEmail = (id: number, version: number) =>
  request<Email>(`/emails/${id}/cancel`, { method: 'POST', body: { version } })

export const createPreDevis = (notes: string, signal?: AbortSignal) =>
  request<PreDevis>('/pre-devis', { method: 'POST', body: { notes }, signal })
export const recalcPreDevis = (change: PreDevisRecalc) =>
  request<PreDevis>('/pre-devis/recalcul', { method: 'POST', body: change })
export const askAssistant = (
  question: string,
  conversationId: string | null,
  signal?: AbortSignal,
) =>
  request<AssistantReply>('/assistant/questions', {
    method: 'POST',
    body: { question, conversation_id: conversationId },
    signal,
  })

export const importNote = (filename: string, text: string) =>
  request<NoteImported>('/imports/notes', { method: 'POST', body: { filename, text } })
export const importInvoice = (filename: string, contentBase64: string) =>
  request<SupplierInvoice>('/imports/factures', {
    method: 'POST',
    body: { filename, content_base64: contentBase64 },
  })
export const getInvoices = (signal?: AbortSignal) =>
  request<SupplierInvoice[]>('/imports/factures', { signal })
