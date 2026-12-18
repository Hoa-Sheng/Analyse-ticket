import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getMeta, type Meta } from '@/api'

/** Phrases du bandeau permanent. Rien tant que le serveur n'a pas répondu. */
export function bannerFor(meta: Meta | null): { text: string; detail?: string } | null {
  if (!meta) return null
  const demo = meta.data_mode === 'demo' ? 'Données de démonstration' : null
  const simulated = meta.email_mode === 'simulation' ? 'Envoi simulé : aucun email ne part' : null
  if (demo) return { text: demo, detail: simulated ?? undefined }
  return simulated ? { text: simulated } : null
}

export const useMetaStore = defineStore('meta', () => {
  const meta = ref<Meta | null>(null)

  async function load() {
    try {
      meta.value = await getMeta()
    } catch {
      meta.value = null // l'API est en panne : le bandeau n'affirme rien
    }
  }

  return { meta, load }
})
