import { defineConfig } from '@playwright/test'
import { API_ENV, AUTH_FILE, LIVE_URL, LOCAL_URL, python, root } from './e2e/env'

// Chaque test repart de la session de Bruno, créée une fois par le projet « authentification ».
const signedIn = { storageState: AUTH_FILE }

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: LIVE_URL ?? LOCAL_URL,
    channel: process.env.PLAYWRIGHT_CHANNEL ?? 'msedge',
    locale: 'fr-FR',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'authentification', testMatch: 'auth.setup.ts' },
    {
      name: 'telephone',
      testIgnore: 'ecrans.spec.ts',
      dependencies: ['authentification'],
      use: { ...signedIn, viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
    },
    {
      name: 'ordinateur',
      dependencies: ['authentification'],
      use: { ...signedIn, viewport: { width: 1440, height: 900 } },
    },
  ],
  // En ligne, rien à lancer : le site tourne déjà.
  webServer: LIVE_URL
    ? undefined
    : [
        {
          // Base neuve à chaque lancement, séparée de la base de travail.
          command: `${python} db/seed_demo.py --reset && ${python} -m uvicorn app.main:app --app-dir backend --port 8001`,
          cwd: root,
          url: 'http://127.0.0.1:8001/api/meta',
          env: API_ENV,
          reuseExistingServer: false,
        },
        {
          command: 'npx vite --host 127.0.0.1 --port 5174 --strictPort',
          url: LOCAL_URL,
          env: { API_URL: 'http://127.0.0.1:8001' },
          reuseExistingServer: false,
        },
      ],
})
