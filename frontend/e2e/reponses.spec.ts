import { expect, test } from '@playwright/test'
import { getEmail, getTicket, ready, resetDb } from './helpers'

test.beforeEach(() => resetDb())

test('répondre à une question chiffrée enregistre l’âge du logement', async ({ page }) => {
  await page.goto('/tickets/9')
  await ready(page)
  const field = page.getByLabel('Ta réponse').first()
  await field.fill('vieux')
  await page.getByRole('button', { name: 'Enregistrer' }).first().click()
  await expect(page.getByText('Écris un nombre, par exemple 25 ou 1548,72.')).toBeVisible()
  await field.fill('25')
  await page.getByRole('button', { name: 'Enregistrer' }).first().click()
  await expect(page.getByRole('region', { name: 'Chantier' })).toContainText('25')
  expect((await getTicket(page.request, 9)).chantier.age_logement_ans.value).toBe(25)
  await page.getByRole('button', { name: 'Passer en cours' }).first().click()
  await expect(page.getByText('En cours', { exact: true }).first()).toBeVisible()
})

test('un montant s’écrit à la française et débloque le devis', async ({ page }) => {
  await page.goto('/tickets/10')
  await ready(page)
  await page.getByLabel('Ta réponse').fill('1 548,72')
  await page.getByLabel('Ta réponse').press('Enter')
  await expect(page.getByText(/1\s548,72\s€ HT/).first()).toBeVisible()
  expect((await getTicket(page.request, 10)).amount_ht.value).toBe(1548.72)
})

test('une réponse donnée par erreur se corrige, et la TVA est à recalculer', async ({ page }) => {
  await page.goto('/tickets/11')
  await ready(page)
  const site = page.getByRole('region', { name: 'Chantier' })
  await site.getByRole('button', { name: 'Modifier : Local professionnel' }).click()
  await expect(site).toContainText('le taux de TVA sera à recalculer')
  const before = (await getTicket(page.request, 11)).chantier.local_professionnel.value
  await site.getByRole('button', { name: before ? 'Non' : 'Oui', exact: true }).click()
  await expect(page.getByRole('region', { name: 'TVA' })).toContainText('À recalculer')
  const after = await getTicket(page.request, 11)
  expect(after.chantier.local_professionnel.value).toBe(!before)
  expect(after.tva.rate_pct.value).toBeNull()
})

test('une information inconnue du chantier se remplit sans toucher à la TVA', async ({ page }) => {
  await page.goto('/tickets/11')
  await ready(page)
  const site = page.getByRole('region', { name: 'Chantier' })
  await site.getByRole('button', { name: 'Répondre : Étage sans ascenseur' }).click()
  await site.getByRole('button', { name: 'Oui', exact: true }).click()
  await expect(site.getByRole('button', { name: 'Modifier : Étage sans ascenseur' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'TVA' })).toContainText(/5,5\s?%/)
})

test('une note ajoutée vide le champ et le dit', async ({ page }) => {
  await page.goto('/tickets/6')
  await ready(page)
  const note = page.getByLabel('Ajouter une note').first()
  await note.fill('Rappeler le client mardi')
  await page.getByRole('button', { name: 'Ajouter la note' }).first().click()
  await expect(page.getByText('Note ajoutée à l’historique.')).toBeVisible()
  await expect(note).toHaveValue('')
  const history = (await getTicket(page.request, 6)).history
  expect(history.filter((h: { kind: string }) => h.kind === 'note')).toHaveLength(1)
})

test('refuser un devis annule son email validé', async ({ page }) => {
  await page.goto('/tickets/12')
  await ready(page)
  await page.getByRole('button', { name: 'Marquer comme refusé' }).click()
  await expect(page.getByText('Refusé', { exact: true }).first()).toBeVisible()
  expect((await getEmail(page.request, 12)).status).toBe('annule')
  await page.goto('/emails/12')
  await ready(page)
  await expect(page.getByRole('button', { name: /^Envoyer à / })).toHaveCount(0)
})

test('un autre prix dans le texte bloque la validation', async ({ page }) => {
  await page.goto('/emails/11')
  await ready(page)
  const body = page.getByLabel('Message')
  await body.fill((await body.inputValue()).replace(/2\s150,00/, '150,00'))
  await page.getByRole('button', { name: 'Enregistrer mes modifications' }).click()
  await expect(page.getByText(/Le texte n'indique pas le bon montant/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Valider cet email' })).toBeDisabled()
})

test('un lecteur d’écran annonce la bonne question avant l’envoi', async ({ page }) => {
  await page.goto('/emails/12')
  await ready(page)
  await page.getByRole('button', { name: /^Envoyer à / }).click()
  await expect(page.getByRole('dialog', { name: 'Envoyer cet email ?' })).toBeVisible()
})

test('la recherche garde l’espace et ignore les accents', async ({ page }) => {
  await page.goto('/tickets')
  await ready(page)
  const search = page.getByLabel('Rechercher')
  await search.pressSequentially('porte ')
  await expect(page).toHaveURL(/q=porte$/)
  await page.waitForTimeout(400)
  await search.pressSequentially('alu')
  await expect(search).toHaveValue('porte alu')
  await expect(page).toHaveURL(/q=porte(\+|%20)alu/)
  await search.fill('helene')
  await expect(page.getByRole('link', { name: /Hélène Rossignol/ }).first()).toBeVisible()
  await page
    .getByRole('link', { name: /Hélène Rossignol/ })
    .first()
    .click()
  await ready(page)
  await page.getByRole('link', { name: 'Tous les tickets' }).click()
  await expect(search).toHaveValue('helene')
})

test('le bandeau de démonstration revient après une panne', async ({ page }) => {
  await page.route('**/api/meta', (route) => route.abort('connectionfailed'))
  await page.goto('/')
  await ready(page)
  await expect(page.getByText('Données de démonstration')).toHaveCount(0)
  await page.unroute('**/api/meta')
  await page.getByRole('link', { name: 'Emails', exact: true }).click()
  await expect(page.getByText('Données de démonstration')).toBeVisible()
})

test('une page trop loin le dit et ramène au début', async ({ page }) => {
  await page.goto('/tickets?page=9')
  await ready(page)
  await expect(page.getByText('Cette page n’existe pas')).toBeVisible()
  await page.getByRole('button', { name: 'Revenir à la première page' }).click()
  await expect(page.getByText('24 tickets')).toBeVisible()
})

test('texte agrandi à 200 % : rien ne dépasse de l’écran', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 })
  for (const path of ['/', '/tickets', '/tickets/11', '/emails', '/emails/11', '/emails/12']) {
    await page.goto(path)
    await ready(page)
    await page.addStyleTag({ content: 'html { font-size: 200% !important }' })
    const width = await page.evaluate(() => document.documentElement.scrollWidth)
    expect(width, path).toBeLessThanOrEqual(360)
  }
})
