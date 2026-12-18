import { execFileSync } from 'node:child_process'
import {
  expect,
  request,
  type APIRequestContext,
  type BrowserContext,
  type Page,
} from '@playwright/test'
import {
  API_ENV,
  AUTH_FILE,
  E2E_LOGIN,
  E2E_PASSWORD,
  LIVE_URL,
  LOCAL_URL,
  python,
  root,
} from './env'

/** Connecte Bruno par l'API et garde sa session dans AUTH_FILE, que chaque test relit. */
export async function loginAndSave() {
  const api = await request.newContext({ baseURL: LIVE_URL ?? LOCAL_URL })
  const response = await api.post('/api/auth/login', {
    data: { login: E2E_LOGIN, password: E2E_PASSWORD },
  })
  expect(response.ok(), 'connexion de Bruno').toBeTruthy()
  const state = await api.storageState({ path: AUTH_FILE })
  await api.dispose()
  return state
}

/**
 * Remet la base de démonstration à zéro (mêmes variables que playwright.config.ts).
 * Cela efface aussi les sessions : on reconnecte Bruno. Dans un test, passer son `context`
 * pour que la page ouverte reçoive la nouvelle session ; sinon le prochain test la lit dans AUTH_FILE.
 */
export async function resetDb(context?: BrowserContext) {
  execFileSync(python, ['db/seed_demo.py', '--reset'], {
    cwd: root,
    stdio: 'pipe',
    env: { ...process.env, ...API_ENV },
  })
  const state = await loginAndSave()
  await context?.addCookies(state.cookies)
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
