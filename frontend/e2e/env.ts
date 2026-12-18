import path from 'node:path'

/** Réglages communs à playwright.config.ts et aux aides des tests : chacun n'est défini qu'ici. */
export const root = path.resolve(process.cwd(), '..')
export const python =
  process.env.PYTHON ?? (process.platform === 'win32' ? 'env\\Scripts\\python' : 'python')

export const LOCAL_URL = 'http://127.0.0.1:5174'
/** Adresse du site en ligne quand on le teste ; sinon on lance le site en local. */
export const LIVE_URL = process.env.BASE_URL

export const E2E_LOGIN = 'bruno'
// En ligne, le vrai mot de passe vient de l'environnement ; en local, db/seed_demo.py crée le compte avec celui-ci.
export const E2E_PASSWORD = LIVE_URL ? (process.env.E2E_PASSWORD ?? '') : 'mot-de-passe-e2e'

/** Variables de l'API de test : base jetable en démonstration, emails simulés. */
export const API_ENV = {
  DATABASE_PATH: 'db/e2e.db',
  DATA_MODE: 'demo',
  EMAIL_MODE: 'simulation',
  DEMO_TODAY: '2026-12-17',
  APP_PASSWORD: E2E_PASSWORD,
}

/** Session de Bruno, écrite par auth.setup.ts et relue par chaque test. */
export const AUTH_FILE = 'e2e/.auth/bruno.json'
