import { expect, test, type Page } from '@playwright/test'
import { getEmail, getTicket, ready, resetDb, sentCount } from './helpers'

test.beforeEach(() => resetDb())

const dialog = (page: Page) => page.getByRole('dialog')

/** Valide l'email 11 puis ouvre la confirmation d'envoi. */
async function openConfirm(page: Page) {
  await page.goto('/emails/11')
  await ready(page)
  await page.getByRole('button', { name: 'Valider cet email' }).click()
  await page.getByRole('button', { name: /^Envoyer à / }).click()
  await expect(dialog(page)).toBeVisible()
}

test('1. de l’accueil à un devis à faire', async ({ page }) => {
  await page.goto('/')
  await ready(page)
  const more = page.getByRole('button', { name: /^Voir les \d+ autres/ })
  if (await more.isVisible()) await more.click()
  await page
    .getByRole('link', { name: /Philippe Garnier : Porte d'entrée alu, logement de 12 ans/ })
    .click()
  await expect(page.getByRole('heading', { level: 1, name: 'Philippe Garnier' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Prochaine action' })).toBeVisible()
  await page.getByRole('button', { name: 'Passer en cours' }).click()
  await expect(page.getByRole('button', { name: 'Préparer l’email du devis' })).toBeVisible()
  expect((await getTicket(page.request, 4)).step).toBe('en_cours')
})

test('2. email : modifier, valider, confirmer, envoyer, retrouver la trace', async ({ page }) => {
  await page.goto('/emails/11')
  await ready(page)
  await page.getByLabel('Objet').fill('Devis porte d’entrée : version relue')
  await page.getByRole('button', { name: 'Enregistrer mes modifications' }).click()
  await page.getByRole('button', { name: 'Valider cet email' }).click()
  await expect(page.getByText('Validé', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Envoyer à marchetti@example.com' }).click()

  const d = dialog(page)
  await expect(d).toBeVisible()
  await expect(d).toContainText('marchetti@example.com')
  await expect(d).toContainText(/2\s?150/)
  await expect(d).toContainText('HT')
  await expect(d).toContainText('L’envoi est simulé')
  await d.getByRole('button', { name: 'Envoyer à marchetti@example.com' }).click()

  await expect(page.getByText('Envoi simulé : aucun email n’est parti')).toBeVisible()
  await expect(page.getByRole('button', { name: /^Envoyer à / })).toHaveCount(0)

  await page.getByRole('link', { name: 'Voir le ticket' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Famille Marchetti' })).toBeVisible()
  const history = page.getByRole('region', { name: 'Historique' })
  await expect(history).toContainText('Email envoyé en simulation')
  await expect(page.getByText('Étape 4 sur 5 : Envoyé')).toBeVisible()
  expect((await getTicket(page.request, 11)).step).toBe('envoye')
})

test('3. un email non validé ne part pas, même par l’API', async ({ request }) => {
  const before = await getEmail(request, 11)
  expect(before.status).toBe('brouillon')
  const r = await request.post('/api/emails/11/send', {
    data: {
      version: before.version,
      recipient: before.recipient,
      amount_ht: before.amount_ht.value,
    },
  })
  expect(r.status()).toBe(409)
  expect((await r.json()).detail.code).toBe('email_non_valide')
  const after = await getEmail(request, 11)
  expect(after.status).toBe('brouillon')
  expect(await sentCount(request, 11)).toBe(0)
})

test('4. modifier un email validé annule sa validation', async ({ page }) => {
  await page.goto('/emails/12')
  await ready(page)
  await expect(page.getByText('Validé', { exact: true })).toBeVisible()
  await page.getByLabel('Message').fill('Bonjour, voici le devis modifié.\n\nCordialement')
  await expect(page.getByText('Si tu enregistres, la validation est annulée.')).toBeVisible()
  await page.getByRole('button', { name: 'Enregistrer mes modifications' }).click()
  await expect(
    page.getByRole('status').filter({ hasText: 'la validation est annulée' }),
  ).toBeVisible()
  await expect(page.getByText('Brouillon', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Valider cet email' })).toBeVisible()
  await expect(page.getByRole('button', { name: /^Envoyer à / })).toHaveCount(0)
  const e = await getEmail(page.request, 12)
  expect(e.status).toBe('brouillon')
  expect(e.validated_at).toBeNull()
})

test('5. un double clic n’envoie qu’un seul email', async ({ page }) => {
  await openConfirm(page)
  await dialog(page).getByRole('button', { name: 'Envoyer à marchetti@example.com' }).dblclick()
  await expect(page.getByText('Envoi simulé : aucun email n’est parti')).toBeVisible()
  expect(await sentCount(page.request, 11)).toBe(1)
  const history = (await getTicket(page.request, 11)).history
  expect(history.filter((h: { kind: string }) => h.kind === 'email_envoye')).toHaveLength(1)
})

test('5 bis. deux envois simultanés par l’API : un seul envoi réel', async ({ request }) => {
  const e = await getEmail(request, 12)
  expect(e.status).toBe('valide')
  const data = { version: e.version, recipient: e.recipient, amount_ht: e.amount_ht.value }
  const [a, b] = await Promise.all([
    request.post('/api/emails/12/send', { data }),
    request.post('/api/emails/12/send', { data }),
  ])
  const statuses = [a.status(), b.status()]
  expect(statuses).toContain(200)
  for (const r of [a, b]) {
    if (r.status() !== 200) expect([409]).toContain(r.status())
  }
  const bodies = await Promise.all([a, b].filter((r) => r.ok()).map((r) => r.json()))
  expect(bodies.filter((x) => !x.already_sent)).toHaveLength(1)
  expect((await getEmail(request, 12)).status).toBe('envoye')
  expect(await sentCount(request, 12)).toBe(1)
})

test('6. TVA inconnue : aucun taux, la question est posée', async ({ page }) => {
  await page.goto('/tickets/6')
  await ready(page)
  const tva = page.getByRole('region', { name: 'TVA' })
  await expect(tva).toContainText('Inconnu')
  await expect(tva).toContainText('À demander')
  await expect(tva).not.toContainText(/\d\s?%/)
  await expect(page.getByRole('region', { name: 'Il manque des informations' })).toBeVisible()
  // Contre-épreuve : le ticket 7 affiche bien son taux.
  await page.goto('/tickets/7')
  await ready(page)
  await expect(page.getByRole('region', { name: 'TVA' })).toContainText(/20\s?%/)
})

test('7. API en panne : message clair, saisie gardée, puis reprise', async ({ page }) => {
  await page.goto('/emails/11')
  await ready(page)
  const body = 'Texte modifié que Bruno ne doit pas perdre.'
  await page.getByLabel('Message').fill(body)

  await page.route('**/api/emails/11', (route) =>
    route.request().method() === 'PATCH' ? route.abort('connectionfailed') : route.continue(),
  )
  await page.getByRole('button', { name: 'Enregistrer mes modifications' }).click()
  await expect(page.getByText('Le serveur ne répond pas')).toBeVisible()
  await expect(page.getByText('Ta saisie est gardée')).toBeVisible()
  await expect(page.getByLabel('Message')).toHaveValue(body)

  await page.unroute('**/api/emails/11')
  await page.getByRole('button', { name: 'Enregistrer mes modifications' }).click()
  await expect(page.getByRole('button', { name: 'Valider cet email' })).toBeVisible()
  await expect(page.getByLabel('Message')).toHaveValue(body)
  expect((await getEmail(page.request, 11)).body).toBe(body)
})

test('7 bis. accueil en panne : message, « Réessayer », aucune fausse donnée', async ({ page }) => {
  await page.route('**/api/dashboard', (route) => route.abort('connectionfailed'))
  await page.goto('/')
  await expect(page.getByText('Le serveur ne répond pas')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Réessayer' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'À traiter maintenant' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: /Famille Marchetti/ })).toHaveCount(0)

  await page.unroute('**/api/dashboard')
  await page.getByRole('button', { name: 'Réessayer' }).click()
  await expect(page.getByRole('heading', { name: 'À traiter maintenant' })).toBeVisible()
})

test('clavier seul : la confirmation se ferme avec Échap et rend le focus', async ({ page }) => {
  await page.goto('/emails/11')
  await ready(page)

  const tabTo = async (name: RegExp) => {
    for (let i = 0; i < 60; i++) {
      await page.keyboard.press('Tab')
      const label = await page.evaluate(() => document.activeElement?.textContent?.trim() ?? '')
      if (name.test(label)) return
    }
    throw new Error(`Le focus n’atteint jamais ${name} au clavier`)
  }

  await tabTo(/^Valider cet email$/)
  await page.keyboard.press('Enter')
  await expect(page.getByText('Validé', { exact: true })).toBeVisible()
  await tabTo(/^Envoyer à marchetti@example.com$/)
  const opener = page.getByRole('button', { name: /^Envoyer à marchetti@example.com$/ })
  await page.keyboard.press('Enter')
  await expect(dialog(page)).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(dialog(page)).toBeHidden()
  await expect(opener).toBeFocused()
})

test('9. le graphique des étapes dit le même nombre que la liste', async ({ page }) => {
  await page.goto('/')
  await ready(page)
  const chart = page.getByRole('region', { name: 'Avancement des devis' })
  const row = chart.getByRole('link', { name: /^Accepté/ })
  const count = Number((await row.innerText()).match(/\d+/)?.[0])
  expect(count).toBeGreaterThan(0)
  await row.click()
  await expect(page).toHaveURL(/step=accepte/)
  await expect(page.getByText(new RegExp(`^${count} tickets?$`))).toBeVisible()
})
