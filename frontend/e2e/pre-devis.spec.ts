import { readFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'
import type { PreDevisRecalc } from '../src/api/types'
import { ready, WIDTHS } from './helpers'

// Réponses produites par le vrai calcul, avec des produits et des prix inventés. Ni LLM ni Neo4j ici.
const QUOTES = JSON.parse(readFileSync('e2e/fixtures/pre-devis.json', 'utf-8'))
const REPLY = {
  conversation_id: 'c1',
  status: 'info_manquante',
  answer: 'Le taux dépend de l’âge du logement.',
  sources: [{ label: 'Règles (démo), ligne 4', sheet: 'Règles (démo)', row: 4 }],
  missing: [
    {
      information: 'local_professionnel',
      reason: 'On ne sait pas si c’est un logement.',
      question: 'Est-ce un logement ou un local professionnel ?',
      input: 'choix',
      choices: [
        { label: 'Logement', value: false },
        { label: 'Local professionnel', value: true },
      ],
    },
  ],
  provider: 'demo',
}

const error = (status: number, code: string, message: string) => ({
  status,
  json: { detail: { code, message } },
})

async function prepare(page: Page) {
  await page.route('**/api/pre-devis', (route) => route.fulfill({ json: QUOTES.brouillon }))
  await page.goto('/pre-devis')
  await ready(page)
  await page.getByLabel('Notes de chantier').fill('Salon : baie 240 alu. 3 volets roulants.')
  await page.getByRole('button', { name: 'Préparer le pré-devis' }).click()
  await expect(page.getByRole('heading', { name: 'Brouillon pour Famille Delmas' })).toBeVisible()
}

test('notes → brouillon sans total inventé, réponse, puis autre produit', async ({ page }) => {
  await prepare(page)
  await expect(page.getByText('Total inconnu pour l’instant')).toBeVisible()
  await expect(page.getByText('Total TTC')).toHaveCount(0)
  await expect(page.getByText('Pour les lignes 1, 2')).toHaveCount(2)

  let sent = {} as PreDevisRecalc
  await page.route('**/api/pre-devis/recalcul', (route) => {
    sent = route.request().postDataJSON()
    return route.fulfill({ json: sent.choices.volets ? QUOTES.autre_choix : QUOTES.complet })
  })
  await page.getByRole('button', { name: 'Logement (habitation)' }).click()
  await expect(page.getByText('Total TTC')).toBeVisible()
  expect(sent.extraction.chantier.local_professionnel).toBe(false)
  expect(sent.extraction.chantier.annee_construction).toBe(1978)

  await page.getByText('Autres produits possibles').nth(1).click()
  await page.getByRole('button', { name: 'Choisir ce produit' }).last().click()
  await expect(page.getByText('Ton choix')).toBeVisible()
  await expect(page.getByText(/4\s521,00\s€/)).toBeVisible()
  expect(sent.choices).toEqual({ volets: 'DEMO-VR-SOL' })

  // Le brouillon reste là quand Bruno va voir une autre page.
  await page.getByRole('link', { name: 'Assistant', exact: true }).click()
  await page.getByRole('link', { name: 'Pré-devis', exact: true }).click()
  await expect(page.getByText(/4\s521,00\s€/)).toBeVisible()
})

test('pré-devis : quota atteint puis annulation, les notes sont gardées', async ({ page }) => {
  await page.goto('/pre-devis')
  await ready(page)
  const notes = page.getByLabel('Notes de chantier')
  await notes.fill('Salon : baie 240 alu.')
  await page.route('**/api/pre-devis', (route) =>
    route.fulfill(error(429, 'quota_atteint', 'Le quota du LLM est atteint. Réessaie dans 13 s.')),
  )
  await page.getByRole('button', { name: 'Préparer le pré-devis' }).click()
  await expect(page.getByRole('alert')).toContainText('Réessaie dans 13 s. Ta saisie est gardée.')
  await expect(notes).toHaveValue('Salon : baie 240 alu.')

  await page.unroute('**/api/pre-devis')
  await page.route('**/api/pre-devis', () => {}) // le serveur ne répond pas encore
  await page.getByRole('button', { name: 'Préparer le pré-devis' }).click()
  await page.getByRole('button', { name: 'Annuler' }).click()
  await expect(page.getByText('Lecture de tes notes')).toHaveCount(0)
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(notes).toHaveValue('Salon : baie 240 alu.')
})

test('assistant : source affichée, réponse par bouton, conversation expirée', async ({ page }) => {
  const sent: { question: string; conversation_id: string | null }[] = []
  await page.route('**/api/assistant/questions', (route) => {
    sent.push(route.request().postDataJSON())
    if (sent.length === 3)
      return route.fulfill(
        error(404, 'conversation_inconnue', 'Cette conversation a expiré. Repose la question.'),
      )
    const done = { ...REPLY, status: 'repondu', answer: 'TVA 10 %.', missing: [], sources: [] }
    return route.fulfill({ json: sent.length === 1 ? REPLY : done })
  })
  await page.goto('/assistant')
  await ready(page)
  const field = page.getByLabel('Ta question')
  await field.fill('Quelle TVA pour une porte ?')
  await page.getByRole('button', { name: 'Poser la question' }).click()
  await expect(page.getByText('Règles (démo), ligne 4')).toBeVisible()
  await expect(field).toHaveValue('')

  await page.getByRole('button', { name: 'Logement', exact: true }).click()
  await expect(page.getByText('TVA 10 %.')).toBeVisible()
  await expect(page.getByText('Réponse sans source, à vérifier.')).toBeVisible()
  expect(sent[1]).toEqual({
    question: 'Est-ce un logement ou un local professionnel ? Logement.',
    conversation_id: 'c1',
  })

  await field.fill('Et pour un volet ?')
  await page.getByRole('button', { name: 'Poser la question' }).click()
  await expect(page.getByRole('alert')).toContainText('Cette conversation a expiré')
  await expect(field).toHaveValue('Et pour un volet ?')
  await page.getByRole('button', { name: 'Poser la question' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
  expect(sent[3].conversation_id).toBeNull()
})

test('mise en page : rien ne dépasse, même en texte agrandi', async ({ page }) => {
  await page.route('**/api/assistant/questions', (route) => route.fulfill({ json: REPLY }))
  await prepare(page)
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      width,
    )
    await page.screenshot({ path: `e2e/captures/pre-devis-${width}.png`, fullPage: true })
  }
  await page.getByRole('link', { name: 'Assistant', exact: true }).click()
  await page.getByLabel('Ta question').fill('Quelle TVA pour une porte ?')
  await page.getByRole('button', { name: 'Poser la question' }).click()
  await expect(page.getByText('Règles (démo), ligne 4')).toBeVisible()
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      width,
    )
    await page.screenshot({ path: `e2e/captures/assistant-${width}.png`, fullPage: true })
  }
  await page.setViewportSize({ width: 360, height: 800 })
  await page.addStyleTag({ content: 'html { font-size: 200% !important }' })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  await page.getByRole('link', { name: 'Pré-devis', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Brouillon pour Famille Delmas' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
})
