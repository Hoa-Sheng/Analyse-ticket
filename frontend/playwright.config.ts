import { defineConfig } from '@playwright/test'

const python =
  process.env.PYTHON ?? (process.platform === 'win32' ? 'env\\Scripts\\python' : 'python')
const root = '..'

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:5174',
    channel: 'msedge',
    locale: 'fr-FR',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'telephone',
      testIgnore: 'ecrans.spec.ts',
      use: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
    },
    { name: 'ordinateur', use: { viewport: { width: 1440, height: 900 } } },
  ],
  webServer: [
    {
      // Base neuve à chaque lancement, séparée de la base de travail.
      command: `${python} db/seed_demo.py --reset && ${python} -m uvicorn app.main:app --app-dir backend --port 8001`,
      cwd: root,
      url: 'http://127.0.0.1:8001/api/meta',
      env: {
        DATABASE_PATH: 'db/e2e.db',
        DATA_MODE: 'demo',
        EMAIL_MODE: 'simulation',
        DEMO_TODAY: '2026-12-17',
      },
      reuseExistingServer: false,
    },
    {
      command: 'npx vite --host 127.0.0.1 --port 5174 --strictPort',
      url: 'http://127.0.0.1:5174',
      env: { API_URL: 'http://127.0.0.1:8001' },
      reuseExistingServer: false,
    },
  ],
})
