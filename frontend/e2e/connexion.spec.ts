import { expect, test, type Page } from '@playwright/test'
import { E2E_LOGIN, E2E_PASSWORD } from './env'

// Ici on teste la connexion elle-même : pas de session de départ.
test.use({ storageState: { cookies: [], origins: [] } })

async function logIn(page: Page, password: string) {
  await page.getByLabel('Identifiant', { exact: true }).fill(E2E_LOGIN)
  await page.getByLabel('Mot de passe', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Se connecter' }).click()
}

test('sans session, les tickets renvoient à la connexion', async ({ page }) => {
  await page.goto('/tickets')
  await expect(page).toHaveURL(/\/connexion\?suite=\/tickets$/)
  await expect(page.getByRole('heading', { level: 1, name: 'Connexion' })).toBeVisible()
})

test('un mauvais mot de passe affiche l’erreur et reste sur la connexion', async ({ page }) => {
  await page.goto('/connexion')
  await logIn(page, 'mauvais-mot-de-passe')
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page).toHaveURL(/\/connexion/)
})

test('le bon mot de passe ramène sur les tickets, et on peut se déconnecter', async ({ page }) => {
  await page.goto('/tickets')
  await logIn(page, E2E_PASSWORD)
  await expect(page).toHaveURL('/tickets')
  await page.getByRole('button', { name: 'Se déconnecter' }).click()
  await expect(page).toHaveURL(/\/connexion/)
  await page.goto('/tickets')
  await expect(page).toHaveURL(/\/connexion/)
})
