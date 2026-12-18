import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { expect, type APIRequestContext, type Page } from '@playwright/test'

const root = path.resolve(process.cwd(), '..')
const python =
  process.env.PYTHON ?? (process.platform === 'win32' ? 'env\\Scripts\\python' : 'python')

/** Remet la base de démonstration à zéro (même base et mêmes variables que playwright.config.ts). */
export function resetDb() {
  execFileSync(python, ['db/seed_demo.py', '--reset'], {
    cwd: root,
    stdio: 'pipe',
    env: {
      ...process.env,
      DATABASE_PATH: 'db/e2e.db',
      DATA_MODE: 'demo',
      EMAIL_MODE: 'simulation',
      DEMO_TODAY: '2026-12-17',
    },
  })
}

/** Attend que la page ait fini de charger : un titre visible et plus aucun « Chargement ». */
export async function ready(page: Page) {
  await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible()
  await expect(page.getByText(/^Chargement/)).toHaveCount(0)
}

export async function getEmail(request: APIRequestContext, id: number) {
  const r = await request.get(`/api/emails/${id}`)
  expect(r.ok()).toBeTruthy()
  return r.json()
}

export async function getTicket(request: APIRequestContext, id: number) {
  const r = await request.get(`/api/tickets/${id}`)
  expect(r.ok()).toBeTruthy()
  return r.json()
}

/** Nombre de lignes d'historique « email envoyé » d'un ticket. */
export async function sentCount(request: APIRequestContext, ticketId: number) {
  const t = await getTicket(request, ticketId)
  return t.history.filter((h: { kind: string }) => h.kind === 'email_envoye').length
}

export const WIDTHS = [360, 390, 768, 1440] as const

/** Les pages du scénario 8 : nom de capture et adresse. */
export const PAGES = [
  ['accueil', '/'],
  ['liste', '/tickets'],
  ['ticket-2', '/tickets/2'],
  ['ticket-6', '/tickets/6'],
  ['ticket-14', '/tickets/14'],
  ['ticket-22', '/tickets/22'],
  ['ticket-23', '/tickets/23'],
  ['emails', '/emails'],
  ['email-11', '/emails/11'],
  ['email-13', '/emails/13'],
  ['email-15', '/emails/15'],
  ['pre-devis-vide', '/pre-devis'],
  ['assistant-vide', '/assistant'],
  ['importer', '/importer'],
  ['mesures', '/mesures'],
] as const

/** Erreurs de console et exceptions de la page, à vérifier en fin de test. */
export function watchConsole(page: Page) {
  const errors: string[] = []
  page.on('console', (m) => m.type() === 'error' && errors.push(`console: ${m.text()}`))
  page.on('response', (r) => r.status() >= 400 && errors.push(`réponse ${r.status()} : ${r.url()}`))
  page.on('pageerror', (e) => errors.push(`exception: ${e.message}`))
  return errors
}
