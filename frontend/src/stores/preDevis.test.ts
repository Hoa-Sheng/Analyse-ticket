import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, test, vi } from 'vitest'
import { ApiError, type PreDevis } from '@/api'
import * as api from '@/api'
import { usePreDevisStore } from './preDevis'

vi.mock('@/api', async (original) => ({
  ...(await original<typeof import('@/api')>()),
  createPreDevis: vi.fn(),
  recalcPreDevis: vi.fn(),
}))

// Seuls les champs lus par le store : le reste de la fiche ne le concerne pas.
const quote = () =>
  ({
    extraction: { chantier: {}, items: [{ id: 'l1', quantity: null }] },
  }) as unknown as PreDevis

const missing = (information: string, lines: string[] = [], product_ref: string | null = null) =>
  ({ information, lines, product_ref }) as PreDevis['missing'][number]

const sentRecalc = () => vi.mocked(api.recalcPreDevis).mock.calls.at(-1)![0]

beforeEach(async () => {
  setActivePinia(createPinia())
  vi.mocked(api.createPreDevis).mockReset().mockResolvedValue(quote())
  vi.mocked(api.recalcPreDevis).mockReset().mockResolvedValue(quote())
})

async function prepared() {
  const store = usePreDevisStore()
  store.notes = '  baie 240  '
  await store.prepare()
  return store
}

test('les notes sont envoyées sans espaces autour', async () => {
  await prepared()
  expect(vi.mocked(api.createPreDevis).mock.calls[0]![0]).toBe('baie 240')
})

test('chaque réponse s’ajoute aux précédentes', async () => {
  const store = await prepared()
  await store.choose('l1', 'P1')
  await store.answer(missing('sw', [], 'P1'), '0.35')
  await store.answer(missing('depose_integrale', ['l1']), true)
  await store.answer(missing('age_logement_ans'), 12)
  expect(sentRecalc()).toMatchObject({
    choices: { l1: 'P1' },
    sw: { P1: 0.35 },
    depose_integrale: { l1: true },
    extraction: { chantier: { age_logement_ans: 12 } },
  })
})

test('une quantité saisie est un nombre', async () => {
  const store = await prepared()
  await store.setQuantity('l1', '3')
  expect(sentRecalc().extraction.items[0]!.quantity).toBe(3)
})

test('une réponse refusée par le serveur n’est pas retenue', async () => {
  const store = await prepared()
  vi.mocked(api.recalcPreDevis).mockRejectedValueOnce(new ApiError(422, 'invalide', 'Refusé'))
  expect(await store.choose('l1', 'MAUVAIS')).toBe(false)
  expect(store.error?.code).toBe('invalide')
  await store.choose('l2', 'P2')
  expect(sentRecalc().choices).toEqual({ l2: 'P2' })
})

test('un nouveau pré-devis oublie les réponses du précédent', async () => {
  const store = await prepared()
  await store.choose('l1', 'P1')
  await store.prepare()
  await store.choose('l2', 'P2')
  expect(sentRecalc().choices).toEqual({ l2: 'P2' })
})

test('annuler la préparation n’est pas une erreur', async () => {
  const store = usePreDevisStore()
  vi.mocked(api.createPreDevis).mockImplementationOnce(
    (_notes, signal) =>
      new Promise((_, reject) =>
        signal?.addEventListener('abort', () => reject(new ApiError(0, 'annule', 'Annulé'))),
      ),
  )
  const preparing = store.prepare()
  expect(store.busy).toBe('prepare')
  store.cancel()
  await preparing
  expect([store.error, store.busy, store.quote]).toEqual([null, null, null])
})

test('pas de recalcul sans pré-devis, ni pendant un autre calcul', async () => {
  const store = usePreDevisStore()
  expect(await store.choose('l1', 'P1')).toBe(false)
  const ready = await prepared()
  vi.mocked(api.recalcPreDevis).mockReturnValueOnce(new Promise(() => {}))
  void ready.choose('l1', 'P1')
  expect(await ready.choose('l1', 'P2')).toBe(false)
  expect(api.recalcPreDevis).toHaveBeenCalledTimes(1)
})
