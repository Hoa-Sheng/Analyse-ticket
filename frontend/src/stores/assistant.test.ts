import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, test, vi } from 'vitest'
import { ApiError, type AssistantReply } from '@/api'
import * as api from '@/api'
import { useAssistantStore } from './assistant'

vi.mock('@/api', async (original) => ({
  ...(await original<typeof import('@/api')>()),
  askAssistant: vi.fn(),
}))

const reply = (answer: string, conversation_id = 'c1'): AssistantReply => ({
  conversation_id,
  status: 'repondu',
  answer,
  sources: [],
  missing: [],
  provider: 'faux',
})

beforeEach(() => {
  setActivePinia(createPinia())
  vi.mocked(api.askAssistant).mockReset()
})

test('la conversation continue avec l’identifiant reçu, et le champ se vide', async () => {
  const store = useAssistantStore()
  vi.mocked(api.askAssistant).mockResolvedValueOnce(reply('10 %'))
  vi.mocked(api.askAssistant).mockResolvedValueOnce(reply('Oui'))
  store.question = '  TVA de P1 ?  '
  await store.ask()
  await store.ask('Et pour P2 ?')
  expect(vi.mocked(api.askAssistant).mock.calls.map((c) => [c[0], c[1]])).toEqual([
    ['TVA de P1 ?', null],
    ['Et pour P2 ?', 'c1'],
  ])
  expect(store.exchanges.map((e) => e.reply.answer)).toEqual(['10 %', 'Oui'])
  expect(store.question).toBe('')
})

test('une question vide ou posée pendant une autre attente n’est pas envoyée', async () => {
  const store = useAssistantStore()
  await store.ask('   ')
  vi.mocked(api.askAssistant).mockReturnValueOnce(new Promise(() => {}))
  void store.ask('Première')
  await store.ask('Seconde')
  expect(api.askAssistant).toHaveBeenCalledTimes(1)
  expect(store.pending).toBe('Première')
})

test('en cas d’erreur, la question reste dans le champ', async () => {
  const store = useAssistantStore()
  vi.mocked(api.askAssistant).mockRejectedValueOnce(
    new ApiError(503, 'llm_indisponible', 'Hors ligne'),
  )
  await store.ask('TVA ?')
  expect([store.question, store.error?.code, store.pending]).toEqual([
    'TVA ?',
    'llm_indisponible',
    null,
  ])
})

test('une conversation expirée repart de zéro à la question suivante', async () => {
  const store = useAssistantStore()
  vi.mocked(api.askAssistant).mockResolvedValueOnce(reply('A', 'vieille'))
  await store.ask('Q1')
  vi.mocked(api.askAssistant).mockRejectedValueOnce(
    new ApiError(404, 'conversation_inconnue', 'Expirée'),
  )
  await store.ask('Q2')
  vi.mocked(api.askAssistant).mockResolvedValueOnce(reply('B', 'neuve'))
  await store.ask('Q2')
  expect(vi.mocked(api.askAssistant).mock.calls.map((c) => c[1])).toEqual([null, 'vieille', null])
})

test('annuler n’affiche pas d’erreur, recommencer efface la conversation', async () => {
  const store = useAssistantStore()
  vi.mocked(api.askAssistant).mockImplementationOnce(
    (_q, _id, signal) =>
      new Promise((_, reject) =>
        signal?.addEventListener('abort', () => reject(new ApiError(0, 'annule', 'Annulé'))),
      ),
  )
  const asking = store.ask('Longue question')
  store.cancel()
  await asking
  expect([store.error, store.pending]).toEqual([null, null])

  vi.mocked(api.askAssistant).mockResolvedValueOnce(reply('A'))
  await store.ask('Q')
  store.restart()
  vi.mocked(api.askAssistant).mockResolvedValueOnce(reply('B'))
  await store.ask('Q')
  expect(store.exchanges).toHaveLength(1)
  expect(vi.mocked(api.askAssistant).mock.calls.at(-1)?.[1]).toBeNull()
})
