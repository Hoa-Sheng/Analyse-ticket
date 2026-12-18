import { expect, test } from 'vitest'
import { ApiError } from '@/api'
import { useRequest } from './useRequest'

/** Promesse résolue à la main, pour croiser deux requêtes. */
function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((ok, ko) => ((resolve = ok), (reject = ko)))
  return { promise, resolve, reject }
}

test('seule la dernière requête lancée s’affiche', async () => {
  const { data, loading, run } = useRequest<string>()
  const slow = deferred<string>()
  const fast = deferred<string>()
  let firstSignal: AbortSignal | undefined
  const first = run((signal) => ((firstSignal = signal), slow.promise))
  const second = run(() => fast.promise)
  expect(firstSignal?.aborted).toBe(true)

  fast.resolve('récente')
  await second
  slow.resolve('ancienne')
  await first
  expect(data.value).toBe('récente')
  expect(loading.value).toBe(false)
})

test('les données restent affichées pendant le rechargement', async () => {
  const { data, loading, run } = useRequest<string>()
  await run(async () => 'liste')
  const reload = deferred<string>()
  const pending = run(() => reload.promise)
  expect([data.value, loading.value]).toEqual(['liste', true])
  reload.resolve('liste à jour')
  await pending
  expect([data.value, loading.value]).toEqual(['liste à jour', false])
})

test('une erreur du contrat est gardée, une autre devient un message générique', async () => {
  const { error, run } = useRequest<string>()
  await run(async () => {
    throw new ApiError(409, 'version_perimee', 'Périmée')
  })
  expect(error.value?.code).toBe('version_perimee')

  await run(async () => {
    throw new TypeError('Failed to fetch')
  })
  expect([error.value?.code, error.value?.message]).toEqual([
    'inconnue',
    'Une erreur est survenue. Réessaie.',
  ])
})

test('une requête annulée ne montre pas d’erreur', async () => {
  const { error, loading, run } = useRequest<string>()
  const old = deferred<string>()
  const first = run(() => old.promise)
  const second = run(async () => 'ok')
  old.reject(new DOMException('aborted', 'AbortError'))
  await Promise.all([first, second])
  expect([error.value, loading.value]).toEqual([null, false])
})
