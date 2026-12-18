import { expect, test, type Page } from '@playwright/test'
import { PAGES, ready, resetDb, watchConsole, WIDTHS } from './helpers'

// Les largeurs sont imposées par le test : seul le projet « ordinateur » le lance (playwright.config.ts).
test.beforeAll(() => resetDb())

const CAPTURED = new Set([
  'accueil',
  'liste',
  'ticket-2',
  'ticket-6',
  'ticket-14',
  'emails',
  'email-11',
])
const shot = (page: Page, name: string, width: number) =>
  page.screenshot({ path: `e2e/captures/${name}-${width}.png`, fullPage: true })

for (const width of WIDTHS) {
  test.describe(`${width} px`, () => {
    test.use({ viewport: { width, height: 800 } })

    for (const [name, url] of PAGES) {
      test(`8. ${name} : pas de défilement horizontal`, async ({ page }) => {
        const errors = watchConsole(page)
        await page.goto(url)
        await ready(page)
        const { scroll, client } = await page.evaluate(() => ({
          scroll: document.documentElement.scrollWidth,
          client: document.documentElement.clientWidth,
        }))
        expect(scroll, `scrollWidth ${scroll} > largeur ${client}`).toBeLessThanOrEqual(client)
        if (CAPTURED.has(name)) await shot(page, name, width)
        expect(errors, 'erreurs de console').toEqual([])
      })
    }

    test('captures : confirmation d’envoi, email envoyé', async ({ page }) => {
      await resetDb(page.context())
      await page.goto('/emails/11')
      await ready(page)
      await page.getByRole('button', { name: 'Valider cet email' }).click()
      await page.getByRole('button', { name: /^Envoyer à / }).click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await page.screenshot({ path: `e2e/captures/confirmation-${width}.png` })
      await page
        .getByRole('dialog')
        .getByRole('button', { name: /^Envoyer à / })
        .click()
      await expect(page.getByText('Envoi simulé : aucun email n’est parti')).toBeVisible()
      await shot(page, 'email-envoye', width)
      await resetDb(page.context())
    })

    test('captures : accueil en panne', async ({ page }) => {
      await page.route('**/api/dashboard', (route) => route.abort('connectionfailed'))
      await page.goto('/')
      await expect(page.getByRole('button', { name: 'Réessayer' })).toBeVisible()
      await shot(page, 'accueil-panne', width)
    })
  })
}

test.describe('360 px : cibles tactiles', () => {
  test.use({ viewport: { width: 360, height: 800 } })

  test('liens et boutons visibles d’au moins 44 px de haut', async ({ page }) => {
    const offenders: string[] = []
    for (const [name, url] of PAGES.filter(([n]) => CAPTURED.has(n))) {
      await page.goto(url)
      await ready(page)
      const small = await page.evaluate(() => {
        const out: string[] = []
        for (const el of document.querySelectorAll<HTMLElement>('a[href], button')) {
          const r = el.getBoundingClientRect()
          const style = getComputedStyle(el)
          if (!r.width || !r.height || style.visibility === 'hidden') continue
          // Lien d'évitement masqué (sr-only) : invisible tant qu'il n'a pas le focus.
          if (r.width <= 1 || style.clipPath !== 'none' || style.clip !== 'auto') continue
          // Lien au milieu d'une phrase : le paragraphe contient d'autres mots que lui.
          const p = el.closest('p')
          if (el.tagName === 'A' && p && p.textContent!.trim() !== el.textContent!.trim()) continue
          if (r.height < 43.5) {
            out.push(
              `${el.tagName.toLowerCase()} « ${el.textContent!.trim().slice(0, 50)} » : ${r.height.toFixed(1)} px`,
            )
          }
        }
        return out
      })
      offenders.push(...small.map((s) => `${name} : ${s}`))
    }
    expect(offenders, 'éléments de moins de 44 px').toEqual([])
  })
})

test('l’icône déclarée par la page existe', async ({ page }) => {
  await page.goto('/')
  const href = await page.locator('link[rel="icon"]').getAttribute('href')
  const r = await page.request.get(href!)
  expect(r.status()).toBe(200)
  expect(r.headers()['content-type']).toContain('image/svg+xml')
})
