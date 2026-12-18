import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'
import { ApiError, createPreDevis, recalcPreDevis, type PreDevis, type PreDevisRecalc } from '@/api'

type Answer = string | number | boolean

/** Le serveur n'enregistre pas encore le pré-devis : le store le garde d'une page à l'autre. */
export const usePreDevisStore = defineStore('preDevis', () => {
  const notes = ref('')
  const quote = shallowRef<PreDevis | null>(null)
  const error = shallowRef<ApiError | null>(null)
  const busy = ref<'prepare' | 'recalc' | null>(null)
  let choices: PreDevisRecalc['choices'] = {}
  let depose: PreDevisRecalc['depose_integrale'] = {}
  let sw: PreDevisRecalc['sw'] = {}
  let controller: AbortController | null = null

  async function run(kind: 'prepare' | 'recalc', call: () => Promise<PreDevis>): Promise<boolean> {
    if (busy.value) return false
    busy.value = kind
    error.value = null
    try {
      quote.value = await call()
      return true
    } catch (e) {
      if (controller?.signal.aborted) return false // Bruno a annulé : ce n'est pas une erreur
      if (!(e instanceof ApiError)) throw e
      error.value = e
      return false
    } finally {
      busy.value = null
    }
  }

  async function prepare() {
    controller = new AbortController()
    const { signal } = controller
    if (await run('prepare', () => createPreDevis(notes.value.trim(), signal))) {
      choices = {}
      depose = {}
      sw = {}
    }
  }
  const cancel = () => controller?.abort()

  /** Envoie les réponses déjà données plus la nouvelle. Elle n'est retenue que si le calcul a marché. */
  async function recalc(change: Partial<PreDevisRecalc>): Promise<boolean> {
    if (!quote.value) return false
    controller = null
    const next = {
      extraction: quote.value.extraction,
      choices,
      depose_integrale: depose,
      sw,
      ...change,
    }
    const done = await run('recalc', () => recalcPreDevis(next))
    if (done) ({ choices, depose_integrale: depose, sw } = next)
    return done
  }

  const choose = (lineId: string, ref: string) => recalc({ choices: { ...choices, [lineId]: ref } })

  function setQuantity(lineId: string, value: Answer) {
    const extraction = quote.value!.extraction
    const items = extraction.items.map((item) =>
      item.id === lineId ? { ...item, quantity: Number(value) } : item,
    )
    return recalc({ extraction: { ...extraction, items } })
  }

  function answer(missing: PreDevis['missing'][number], value: Answer) {
    if (missing.information === 'sw' && missing.product_ref)
      return recalc({ sw: { ...sw, [missing.product_ref]: Number(value) } })
    if (missing.information === 'depose_integrale') {
      const lines = Object.fromEntries(missing.lines.map((id) => [id, value as boolean]))
      return recalc({ depose_integrale: { ...depose, ...lines } })
    }
    const extraction = quote.value!.extraction
    const chantier = { ...extraction.chantier, [missing.information]: value as number | boolean }
    return recalc({ extraction: { ...extraction, chantier } })
  }

  return { notes, quote, error, busy, prepare, cancel, choose, setQuantity, answer }
})
