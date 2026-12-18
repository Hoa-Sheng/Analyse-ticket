import { expect, test, type Page } from '@playwright/test'
import type { NoteImported, SupplierInvoice } from '../src/api/types'
import { ready, watchConsole } from './helpers'

// Réponses inventées : ni LLM ni OCR ici.
const NOTE: NoteImported = {
  ticket_id: 25,
  reference: 'NC-2026-001',
  step: 'info_manquante',
  client: 'Famille Delmas',
  subject: 'Baie 240 alu du salon (+ 1 autre)',
  lines: 2,
  lines_priced: 0,
  questions: 3,
  to_clarify: ['Couleur des volets'],
}
const INVOICE: SupplierInvoice = {
  id: 1,
  filename: 'scan_demo.jpg',
  number: 'FA1',
  supplier: 'KPRO Menuiseries',
  invoice_date: '2026-02-01',
  client: 'ATELIERS MICHEL (fictif) · Angers',
  total_ht: 350,
  tva_pct: 20,
  tva_amount: 70,
  total_ttc: 420,
  mention: null,
  to_check: ['quantité illisible, ligne 2 : ??'],
  imported_at: '2026-12-17T10:00:00+00:00',
  lines: [
    {
      rank: 1,
      product_ref: 'PF-PVC',
      label: 'Porte-fenêtre PVC',
      quantity: 2,
      quantity_raw: '2',
      quantity_computed: false,
      unit_price_ht: 100,
    },
    {
      rank: 2,
      product_ref: 'VB-BOIS',
      label: 'Volet battant bois',
      quantity: null,
      quantity_raw: '??',
      quantity_computed: false,
      unit_price_ht: 50,
    },
  ],
}
const JPEG = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0x00])

async function open(page: Page, invoices: SupplierInvoice[] = []) {
  await page.route('**/api/imports/factures', (route) =>
    route.request().method() === 'GET' ? route.fulfill({ json: invoices }) : route.fallback(),
  )
  await page.goto('/importer')
  await ready(page)
}

/** Glisse des fichiers sur la zone, comme depuis l'explorateur. */
async function drop(
  page: Page,
  zone: number,
  files: { name: string; type: string; text: string }[],
) {
  const data = await page.evaluateHandle((list) => {
    const transfer = new DataTransfer()
    for (const f of list) transfer.items.add(new File([f.text], f.name, { type: f.type }))
    return transfer
  }, files)
  const target = page.getByTestId('drop-zone').nth(zone)
  await target.dispatchEvent('dragenter', { dataTransfer: data })
  await expect(target).toContainText('Lâche les fichiers ici')
  await target.dispatchEvent('drop', { dataTransfer: data })
}

test('une note déposée devient un devis, avec son lien', async ({ page }) => {
  const errors = watchConsole(page)
  let sent: unknown = null
  await page.route('**/api/imports/notes', (route) => {
    sent = route.request().postDataJSON()
    return route.fulfill({ status: 201, json: NOTE })
  })
  await open(page)
  await drop(page, 0, [{ name: 'note_99.txt', type: 'text/plain', text: 'Baie 240 alu salon' }])

  await expect(page.getByText('Importé', { exact: true })).toBeVisible()
  expect(sent).toEqual({ filename: 'note_99.txt', text: 'Baie 240 alu salon' })
  await expect(page.getByRole('link', { name: 'Devis NC-2026-001' })).toHaveAttribute(
    'href',
    '/tickets/25',
  )
  await expect(page.getByText('2 ouvrages, 0 chiffré, 3 questions à poser.')).toBeVisible()
  expect(errors).toEqual([])
})

test('une note déjà importée est signalée, sans nouveau devis', async ({ page }) => {
  await page.route('**/api/imports/notes', (route) =>
    route.fulfill({
      status: 409,
      json: {
        detail: {
          code: 'deja_importe',
          message: 'Cette note est déjà importée : devis NC-2026-001.',
          ticket_id: 25,
        },
      },
    }),
  )
  await open(page)
  await page
    .getByLabel('Choisir des fichiers : notes de chantier')
    .setInputFiles({ name: 'note.txt', mimeType: 'text/plain', buffer: Buffer.from('x') })
  await expect(page.getByText('Déjà importé', { exact: true })).toBeVisible()
  await expect(page.getByText('Cette note est déjà importée : devis NC-2026-001.')).toBeVisible()
})

test('une facture scannée est lue et rejoint la liste, lectures douteuses comprises', async ({
  page,
}) => {
  let invoices: SupplierInvoice[] = []
  await page.route('**/api/imports/factures', (route) => {
    if (route.request().method() === 'GET') return route.fulfill({ json: invoices })
    const body = route.request().postDataJSON()
    expect(body.filename).toBe('scan_demo.jpg')
    expect(Buffer.from(body.content_base64, 'base64')).toEqual(JPEG)
    invoices = [INVOICE]
    return route.fulfill({ status: 201, json: INVOICE })
  })
  await page.goto('/importer')
  await ready(page)
  await expect(page.getByText('Aucune facture pour l’instant.')).toBeVisible()

  await page
    .getByLabel('Choisir des fichiers : factures fournisseurs scannées')
    .setInputFiles({ name: 'scan_demo.jpg', mimeType: 'image/jpeg', buffer: JPEG })
  await expect(page.getByText('Importé', { exact: true })).toBeVisible()

  const saved = page.getByRole('region', { name: 'Factures fournisseurs enregistrées' })
  await saved.getByText('KPRO Menuiseries').click()
  await expect(saved.getByText('illisible (??)')).toBeVisible()
  await expect(saved.getByText('quantité illisible, ligne 2 : ??')).toBeVisible()
})

test('un fichier au mauvais format est refusé sans appel au serveur', async ({ page }) => {
  let posted = false
  await page.route('**/api/imports/factures', (route) => {
    if (route.request().method() === 'GET') return route.fulfill({ json: [] })
    posted = true
    return route.fulfill({ status: 201, json: INVOICE })
  })
  await page.goto('/importer')
  await ready(page)
  await drop(page, 1, [{ name: 'devis.pdf', type: 'application/pdf', text: '%PDF' }])
  await expect(page.getByText('Format non accepté : JPEG ou PNG seulement.')).toBeVisible()
  expect(posted).toBe(false)
})

test('l’accueil mène à l’import, aussi sur téléphone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await ready(page)
  await page.getByRole('link', { name: 'Importer des fichiers' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Importer' })).toBeVisible()
})
