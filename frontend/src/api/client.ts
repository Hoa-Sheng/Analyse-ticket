import { router } from '@/router'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly retryAfterSeconds: number | null = null,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null)
  const detail = body?.detail
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    return new ApiError(
      response.status,
      detail.code,
      detail.message,
      detail.retry_after_s ?? (Number(response.headers.get('Retry-After')) || null),
    )
  }
  if (response.status === 422) {
    return new ApiError(
      422,
      'entree_invalide',
      'Une information saisie n’est pas valide. Vérifie les champs.',
    )
  }
  return new ApiError(
    response.status,
    'serveur',
    body === null // notre API répond toujours en JSON : sans JSON, c'est qu'elle n'est pas lancée
      ? 'Le serveur ne répond pas. Vérifie qu’il est lancé, puis réessaie.'
      : 'Le serveur a un problème. Réessaie dans un instant ; ta saisie est gardée.',
  )
}

/** Seul point d'appel au serveur. Une panne lève une ApiError, sans jamais revenir à des données fictives. */
export async function request<T>(
  path: string,
  options: { method?: 'GET' | 'POST' | 'PATCH'; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? 'GET',
      headers: options.body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(
      0,
      'reseau',
      'Le serveur ne répond pas. Vérifie ta connexion, puis réessaie.',
    )
  }
  if (!response.ok) {
    const error = await toApiError(response)
    // Seul endroit qui gère « pas connecté » : on renvoie vers la connexion, puis on laisse l'appelant s'arrêter.
    if (error.code === 'non_connecte' && router.currentRoute.value.name !== 'login') {
      await router.replace({ name: 'login', query: { suite: router.currentRoute.value.fullPath } })
    }
    throw error
  }
  return response.json() as Promise<T>
}
