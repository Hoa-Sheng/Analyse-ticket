import { test as setup } from '@playwright/test'
import { loginAndSave } from './helpers'

setup('connexion de Bruno', async () => {
  await loginAndSave()
})
