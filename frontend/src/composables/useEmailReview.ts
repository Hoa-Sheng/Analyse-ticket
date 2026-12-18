import { computed, reactive, ref, shallowRef } from 'vue'
import {
  ApiError,
  cancelEmail,
  getEmail,
  patchEmail,
  sendEmail,
  validateEmail,
  type Email,
} from '@/api'

type Action = 'save' | 'validate' | 'send' | 'cancel'

/** Relecture d'un email : modifier, enregistrer, valider, envoyer. Un texte saisi n'est jamais effacé sans que Bruno l'ait choisi. */
export function useEmailReview(id: number) {
  const email = shallowRef<Email | null>(null)
  const form = reactive({ recipient: '', subject: '', body: '' })
  const loading = ref(true)
  const loadError = ref<ApiError | null>(null)
  const actionError = ref<ApiError | null>(null)
  const stale = ref(false) // 409 version_perimee : l'email a changé ailleurs
  const busy = ref<Action | null>(null)
  const validationCancelled = ref(false)
  const alreadySent = ref(false)

  const editable = computed(() =>
    ['brouillon', 'valide', 'echec'].includes(email.value?.status ?? ''),
  )
  const canCancel = computed(() => editable.value)
  const dirty = computed(
    () =>
      email.value !== null &&
      (form.recipient !== (email.value.recipient ?? '') ||
        form.subject !== email.value.subject ||
        form.body !== email.value.body),
  )
  const blocking = computed(() => email.value?.alerts.filter((a) => a.level === 'bloquant') ?? [])
  const alerts = computed(() =>
    [...(email.value?.alerts ?? [])].sort(
      (a, b) => Number(b.level === 'bloquant') - Number(a.level === 'bloquant'),
    ),
  )
  const canValidate = computed(
    () =>
      ['brouillon', 'echec'].includes(email.value?.status ?? '') &&
      !dirty.value &&
      blocking.value.length === 0,
  )
  const canSend = computed(
    () => email.value?.status === 'valide' && !dirty.value && Boolean(email.value.recipient),
  )

  /** Un seul bouton principal à la fois : enregistrer, puis valider, puis envoyer. */
  const primary = computed<'save' | 'validate' | 'send' | null>(() => {
    if (!editable.value) return null
    if (dirty.value) return 'save'
    if (canValidate.value || ['brouillon', 'echec'].includes(email.value?.status ?? '')) {
      return 'validate'
    }
    return canSend.value ? 'send' : null
  })

  function fill(e: Email) {
    form.recipient = e.recipient ?? ''
    form.subject = e.subject
    form.body = e.body
  }

  async function load() {
    loading.value = true
    loadError.value = null
    try {
      const e = await getEmail(id)
      email.value = e
      fill(e)
    } catch (e) {
      loadError.value =
        e instanceof ApiError ? e : new ApiError(0, 'inconnue', 'Erreur inattendue.')
    } finally {
      loading.value = false
    }
  }

  /** Une seule action à la fois : un deuxième clic pendant la première est ignoré. */
  async function act(action: Action, call: (e: Email) => Promise<Email>) {
    const current = email.value
    if (busy.value || !current) return
    busy.value = action
    actionError.value = null
    try {
      const updated = await call(current)
      email.value = updated
      return updated
    } catch (e) {
      if (!(e instanceof ApiError)) throw e
      if (e.code === 'version_perimee') stale.value = true
      else {
        if (e.code === 'envoi_en_cours') await reload(true) // un envoi tourne déjà : on affiche l'état réel
        actionError.value = e
      }
    } finally {
      busy.value = null
    }
  }

  async function save() {
    if (!dirty.value) return
    const updated = await act('save', (e) => {
      const changes: { recipient?: string; subject?: string; body?: string } = {}
      if (form.recipient !== (e.recipient ?? '')) changes.recipient = form.recipient
      if (form.subject !== e.subject) changes.subject = form.subject
      if (form.body !== e.body) changes.body = form.body
      return patchEmail(id, { version: e.version, ...changes })
    })
    if (updated) {
      fill(updated)
      validationCancelled.value = Boolean(updated.validation_cancelled)
    }
  }

  async function validate() {
    if (!canValidate.value) return
    if (await act('validate', (e) => validateEmail(id, e.version)))
      validationCancelled.value = false
  }

  async function send() {
    if (!canSend.value) return
    const updated = await act('send', (e) =>
      sendEmail(id, {
        version: e.version,
        recipient: e.recipient ?? '',
        amount_ht: e.amount_ht.value,
      }),
    )
    if (updated) alreadySent.value = Boolean(updated.already_sent)
  }

  async function cancel() {
    await act('cancel', (e) => cancelEmail(id, e.version))
  }

  /** Recharge la version du serveur. `keepTyped` garde le texte saisi dans les champs. */
  async function reload(keepTyped: boolean) {
    try {
      const old = email.value
      const e = await getEmail(id)
      email.value = e
      if (!keepTyped) fill(e)
      else {
        // On garde seulement les champs que Bruno a modifiés ; les autres prennent la version du serveur.
        if (form.recipient === (old?.recipient ?? '')) form.recipient = e.recipient ?? ''
        if (form.subject === old?.subject) form.subject = e.subject
        if (form.body === old?.body) form.body = e.body
      }
      stale.value = false
      actionError.value = null
    } catch (e) {
      actionError.value = e instanceof ApiError ? e : null
    }
  }

  return {
    email,
    form,
    loading,
    loadError,
    actionError,
    stale,
    busy,
    validationCancelled,
    alreadySent,
    editable,
    canCancel,
    primary,
    dirty,
    blocking,
    alerts,
    canValidate,
    canSend,
    load,
    save,
    validate,
    send,
    cancel,
    reload,
  }
}
