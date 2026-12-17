import { getCurrentScope, onScopeDispose, ref, shallowRef } from 'vue'
import { ApiError } from '@/api'

/** Une requête à la fois : lancer la suivante annule la précédente. Les données déjà affichées restent pendant le rechargement. */
export function useRequest<T>() {
  const data = shallowRef<T | null>(null)
  const error = shallowRef<ApiError | null>(null)
  const loading = ref(false)
  let controller: AbortController | null = null

  async function run(call: (signal: AbortSignal) => Promise<T>) {
    controller?.abort()
    const mine = (controller = new AbortController())
    loading.value = true
    error.value = null
    try {
      const result = await call(mine.signal)
      if (!mine.signal.aborted) data.value = result
    } catch (e) {
      if (mine.signal.aborted) return
      error.value =
        e instanceof ApiError
          ? e
          : new ApiError(0, 'inconnue', 'Une erreur est survenue. Réessaie.')
    } finally {
      if (controller === mine) loading.value = false
    }
  }

  if (getCurrentScope()) onScopeDispose(() => controller?.abort())
  return { data, error, loading, run }
}
