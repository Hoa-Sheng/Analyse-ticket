import { afterEach, expect, test, vi } from 'vitest'
import { ApiError, toQuery } from '.'
import { request } from './client'

const reply = (body: BodyInit | null, init: ResponseInit) =>
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body, init)))

afterEach(() => vi.unstubAllGlobals())

test('une erreur métier garde son code et son message', async () => {
  reply(JSON.stringify({ detail: { code: 'email_non_valide', message: 'Valide-le avant.' } }), {
    status: 409,
  })
  await expect(request('/emails/1/send')).rejects.toMatchObject({
    status: 409,
    code: 'email_non_valide',
    message: 'Valide-le avant.',
  })
})

test('une réponse illisible du serveur reste une erreur claire', async () => {
  reply('<html>Bad gateway</html>', { status: 502 })
  await expect(request('/dashboard')).rejects.toMatchObject({ status: 502, code: 'serveur' })
})

test('un serveur injoignable lève une ApiError, jamais de fausses données', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
  await expect(request('/dashboard')).rejects.toBeInstanceOf(ApiError)
})

test('les filtres répétés et vides sont bien écrits dans l’URL', () => {
  expect(toQuery({ step: ['envoye', 'a_faire'], q: '', overdue: true })).toBe(
    '?step=envoye&step=a_faire&overdue=true',
  )
  expect(toQuery({})).toBe('')
})
