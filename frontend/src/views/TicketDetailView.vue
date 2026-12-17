<script setup lang="ts">
import { computed, nextTick, onMounted, ref, useTemplateRef } from 'vue'
import { useRouter } from 'vue-router'
import {
  ApiError,
  createEmail,
  getTicket,
  patchTicket,
  type Chantier,
  type EmailKind,
  type Step,
  type TicketDetail,
  type TicketPatch,
} from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import EmailStatusBadge from '@/components/EmailStatusBadge.vue'
import IssueTags from '@/components/IssueTags.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import KnownValue from '@/components/KnownValue.vue'
import MissingAnswer from '@/components/MissingAnswer.vue'
import StateBlock from '@/components/StateBlock.vue'
import StepBadge from '@/components/StepBadge.vue'
import StepRuler from '@/components/StepRuler.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { useRequest } from '@/composables/useRequest'
import {
  ACTOR_LABELS,
  CHANTIER_LABELS,
  EMAIL_CREATE_LABELS,
  EMAIL_KIND_LABELS,
  MAPPING_LABELS,
  STEP_ACTION_LABELS,
} from '@/constants/labels'
import { formatAmount, formatDateTime, formatOverdue } from '@/utils/format'

const props = defineProps<{ id: string }>()
const router = useRouter()
const ticketId = Number(props.id)
// On revient à la liste telle qu'elle était, avec ses filtres.
const cameFrom = String(window.history.state?.back ?? '')
const listLink = /^\/tickets(\?|$)/.test(cameFrom) ? cameFrom : '/tickets'

const ticket = useRequest<TicketDetail>()
const load = () => ticket.run((signal) => getTicket(ticketId, signal))
onMounted(load)

const t = computed(() => ticket.data.value)
usePageTitle(() => (t.value ? `${t.value.client.name}, ${t.value.subject}` : 'Ticket'))

// Toute écriture envoie la version affichée. La réponse remplace le ticket.
const busy = ref(false)
const actionError = ref<string | null>(null)
const changedElsewhere = ref(false)
const errorBox = useTemplateRef('errorBox')

/** L'erreur est en haut de page : on y amène Bruno, qui a pu cliquer bien plus bas. */
async function showError(message: string) {
  actionError.value = message
  await nextTick()
  errorBox.value?.scrollIntoView?.({ block: 'center' })
}

/** Vrai si l'écriture a réussi. */
async function write(call: () => Promise<TicketDetail>): Promise<boolean> {
  if (busy.value) return false
  busy.value = true
  actionError.value = null
  try {
    ticket.data.value = await call()
    changedElsewhere.value = false
    return true
  } catch (e) {
    if (!(e instanceof ApiError)) throw e
    changedElsewhere.value = e.code === 'version_perimee'
    await showError(e.message)
    return false
  } finally {
    busy.value = false
  }
}

async function reload() {
  await load()
  if (!ticket.error.value) actionError.value = null
}

const patch = (change: Omit<TicketPatch, 'version'>) =>
  write(() => patchTicket(ticketId, { version: t.value!.version, ...change }))
const changeStep = (step: Step) => patch({ step })
const isChantierField = (information: string) => information in CHANTIER_LABELS
const canAnswer = (information: string) =>
  isChantierField(information) || information === 'montant_ht'
const answer = (information: string) => async (value: string | number | boolean) => {
  const saved = await patch(
    information === 'montant_ht'
      ? { amount_ht: Number(value) }
      : { chantier: { [information]: value as number | boolean } },
  )
  if (saved) editing.value = null
  return saved
}
const addNote = (text: string | number | boolean) => patch({ note: String(text) })

// Corriger une réponse déjà donnée. Après l'envoi du devis, ses données ne bougent plus.
const editing = ref<string | null>(null)
const canCorrect = computed(
  () => t.value !== null && !['envoye', 'accepte', 'refuse'].includes(t.value.step),
)
const TVA_INPUTS = ['age_logement_ans', 'local_professionnel', 'agencement_mobilier_pur']
/** Une question déjà posée plus haut dans la page n'a pas de second bouton. */
const isAsked = (information: string) =>
  t.value?.missing_info.some((m) => m.information === information) ?? false
const editLabel = (key: keyof Chantier) => {
  if (editing.value === key) return 'Fermer'
  return t.value?.chantier[key].value === null ? 'Répondre' : 'Modifier'
}
const YES_NO = [
  { label: 'Oui', value: true },
  { label: 'Non', value: false },
]
const correction = (information: keyof Chantier | 'montant_ht') => ({
  question: information === 'montant_ht' ? 'Montant HT du devis' : CHANTIER_LABELS[information],
  reason:
    TVA_INPUTS.includes(information) && t.value?.tva.rate_pct.value != null
      ? 'Si tu changes cette réponse, le taux de TVA sera à recalculer.'
      : undefined,
  input: ['montant_ht', 'age_logement_ans'].includes(information)
    ? ('nombre' as const)
    : ('choix' as const),
  choices: YES_NO,
})

async function prepareEmail(kind: EmailKind) {
  if (busy.value) return
  busy.value = true
  actionError.value = null
  try {
    const email = await createEmail(ticketId, kind)
    await router.push(`/emails/${email.id}`)
  } catch (e) {
    if (!(e instanceof ApiError)) throw e
    await showError(e.message)
  } finally {
    busy.value = false
  }
}

// Le bouton d'étape « envoyé » depuis « à valider » n'existe pas : seul l'envoi d'un email le fait.
const allowed = computed(() =>
  (t.value?.allowed_steps ?? []).filter((s) => !(t.value?.step === 'a_valider' && s === 'envoye')),
)
const stepLabel = (s: Step) =>
  t.value?.step === 'a_clarifier' && s === 'envoye'
    ? 'Le devis était déjà envoyé'
    : STEP_ACTION_LABELS[s]

const EMAIL_BY_STEP: Partial<Record<Step, EmailKind[]>> = {
  a_clarifier: ['demande_info'],
  a_faire: ['demande_info'],
  en_cours: ['envoi_devis', 'demande_info'],
  info_manquante: ['demande_info'],
  a_valider: ['envoi_devis'],
  envoye: ['relance'],
}
const emailKinds = computed(() => (t.value ? (EMAIL_BY_STEP[t.value.step] ?? []) : []))
const pendingEmail = (kind: EmailKind) =>
  t.value?.emails.find((e) => e.kind === kind && e.status !== 'envoye' && e.status !== 'annule')

// Le geste de « Prochaine action », d'après le type d'action donné par l'API.
const EMAIL_FOR_ACTION: Record<string, EmailKind> = {
  valider_email: 'envoi_devis',
  terminer_devis: 'envoi_devis',
  relancer: 'relance',
  demander_info: 'demande_info',
}
type Gesture =
  | { type: 'clarify' }
  | { type: 'open'; emailId: number }
  | { type: 'create'; kind: EmailKind }
  | { type: 'step'; step: Step }
const gesture = computed<Gesture | null>(() => {
  const action = t.value?.next_action?.kind
  if (!t.value || !action) return null
  if (action === 'clarifier') return { type: 'clarify' }
  if (action === 'preparer_devis' || action === 'reprendre') {
    return allowed.value.includes('en_cours') ? { type: 'step', step: 'en_cours' } : null
  }
  const kind = EMAIL_FOR_ACTION[action]
  if (!kind) return null
  const pending = pendingEmail(kind)
  if (pending) return { type: 'open', emailId: pending.id }
  return emailKinds.value.includes(kind) ? { type: 'create', kind } : null
})

const stepButtons = computed(() => {
  const used = gesture.value?.type === 'step' ? gesture.value.step : null
  return allowed.value.filter((s) => s !== used)
})
// Les autres emails possibles : pas celui de la prochaine action, ni un type déjà en attente.
const otherEmailKinds = computed(() =>
  emailKinds.value.filter(
    (k) => !pendingEmail(k) && !(gesture.value?.type === 'create' && gesture.value.kind === k),
  ),
)
const chantierKeys = Object.keys(CHANTIER_LABELS) as (keyof Chantier)[]
</script>

<template>
  <StateBlock v-if="ticket.loading.value && !t" kind="loading" title="Chargement du ticket" />
  <StateBlock
    v-else-if="ticket.error.value?.status === 404 && !t"
    kind="empty"
    title="Ce ticket n’existe pas"
    text="Il a peut-être été supprimé, ou le lien est faux."
  >
    <template #action>
      <RouterLink
        to="/tickets"
        class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
      >
        Voir les tickets
      </RouterLink>
    </template>
  </StateBlock>
  <ErrorBlock
    v-else-if="ticket.error.value && !t"
    :message="ticket.error.value.message"
    @retry="load"
  />

  <div v-else-if="t" class="flex flex-col gap-8">
    <header class="flex flex-col gap-3">
      <p>
        <RouterLink
          :to="listLink"
          class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
        >
          Tous les tickets
        </RouterLink>
      </p>
      <h1 class="text-2xl font-bold">{{ t.client.name }}</h1>
      <p class="text-lg">{{ t.subject }}</p>
      <p class="flex flex-wrap items-center gap-2">
        <StepBadge :step="t.step" />
        <span v-if="t.city" class="text-ardoise-claire">{{ t.city }}</span>
        <span class="text-ardoise-claire">Référence {{ t.reference }}</span>
      </p>
      <IssueTags :issues="t.issues" />
      <StepRuler :step="t.step" />
      <p v-if="t.overdue_days !== null" class="text-crayon font-bold">
        {{ formatOverdue(t.overdue_days) }}.
      </p>
      <div class="flex flex-wrap items-center gap-x-4">
        <p>Montant : <KnownValue :known="t.amount_ht" kind="amount" /></p>
        <button
          v-if="canCorrect && t.amount_ht.value !== null"
          type="button"
          class="text-cordeau min-h-touch px-1 font-bold underline"
          :aria-expanded="editing === 'montant_ht'"
          @click="editing = editing === 'montant_ht' ? null : 'montant_ht'"
        >
          {{ editing === 'montant_ht' ? 'Fermer' : 'Modifier le montant' }}
        </button>
      </div>
      <MissingAnswer
        v-if="editing === 'montant_ht'"
        :missing="correction('montant_ht')"
        :busy="busy"
        :save="answer('montant_ht')"
      />
    </header>

    <div v-if="actionError" ref="errorBox">
      <StateBlock kind="error" title="Ça n’a pas marché" :text="actionError">
        <template v-if="changedElsewhere" #action>
          <BaseButton variant="secondary" @click="reload">Recharger le ticket</BaseButton>
        </template>
      </StateBlock>
    </div>

    <div class="grid grid-cols-1 gap-8 xl:grid-cols-2 xl:items-start">
      <div class="flex flex-col gap-8">
        <section
          v-if="t.next_action && gesture"
          aria-labelledby="suite"
          class="border-cordeau bg-cordeau-pale rounded-control flex flex-col gap-3 border-2 p-4"
        >
          <h2 id="suite" class="text-xl font-bold">Prochaine action</h2>
          <p class="text-lg font-bold">{{ t.next_action.label }}</p>
          <template v-if="gesture.type === 'clarify'">
            <p>
              Le suivi d’origine ne dit pas où en est ce devis. Valeur d’origine :
              <code class="tabular">{{ t.source_status || 'vide' }}</code>
            </p>
            <div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
              <BaseButton
                v-for="s in allowed"
                :key="s"
                variant="secondary"
                :disabled="busy"
                @click="changeStep(s)"
              >
                {{ stepLabel(s) }}
              </BaseButton>
            </div>
          </template>
          <RouterLink
            v-else-if="gesture.type === 'open'"
            :to="`/emails/${gesture.emailId}`"
            class="bg-cordeau text-surface rounded-control min-h-touch-lg border-cordeau inline-flex items-center justify-center border-2 px-5 font-bold"
          >
            Relire l’email en cours
          </RouterLink>
          <BaseButton
            v-else-if="gesture.type === 'create'"
            :loading="busy"
            @click="prepareEmail(gesture.kind)"
          >
            {{ EMAIL_CREATE_LABELS[gesture.kind] }}
          </BaseButton>
          <BaseButton v-else :loading="busy" @click="changeStep(gesture.step)">
            {{ STEP_ACTION_LABELS[gesture.step] }}
          </BaseButton>
        </section>
        <p v-else-if="t.next_action" class="text-lg font-bold">{{ t.next_action.label }}.</p>

        <section v-if="t.missing_info.length" aria-labelledby="manque" class="flex flex-col gap-4">
          <h2 id="manque" class="text-xl font-bold">Il manque des informations</h2>
          <div
            v-for="m in t.missing_info"
            :key="m.information"
            class="bg-surface border-chene rounded-control border-l-4 p-4"
          >
            <MissingAnswer
              :missing="m"
              :busy="busy"
              :note-only="!canAnswer(m.information)"
              :save="canAnswer(m.information) ? answer(m.information) : addNote"
            />
          </div>
        </section>

        <section
          v-if="t.step !== 'a_clarifier' && stepButtons.length"
          aria-labelledby="etapes"
          class="flex flex-col gap-3"
        >
          <h2 id="etapes" class="text-xl font-bold">Changer l’étape</h2>
          <div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <BaseButton
              v-for="s in stepButtons"
              :key="s"
              variant="secondary"
              :disabled="busy"
              @click="changeStep(s)"
            >
              {{ stepLabel(s) }}
            </BaseButton>
          </div>
        </section>

        <section v-if="otherEmailKinds.length" aria-labelledby="ecrire" class="flex flex-col gap-3">
          <h2 id="ecrire" class="text-xl font-bold">Écrire au client</h2>
          <div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <BaseButton
              v-for="kind in otherEmailKinds"
              :key="kind"
              variant="secondary"
              :disabled="busy"
              @click="prepareEmail(kind)"
            >
              {{ EMAIL_CREATE_LABELS[kind] }}
            </BaseButton>
          </div>
        </section>

        <section aria-labelledby="devis" class="flex flex-col gap-3">
          <h2 id="devis" class="text-xl font-bold">Lignes du devis</h2>
          <StateBlock v-if="!t.lines.length" kind="empty" title="Aucune ligne pour ce devis" />
          <ul v-else class="bg-surface border-trait rounded-control divide-trait divide-y border">
            <li v-for="line in t.lines" :key="line.rank" class="flex flex-col gap-1 p-4">
              <p class="font-bold">{{ line.label }}</p>
              <p class="text-ardoise-claire">
                {{ MAPPING_LABELS[line.mapping_status]
                }}<template v-if="line.product_ref"> · {{ line.product_ref }}</template>
              </p>
              <p>
                Quantité :
                <span v-if="line.quantity !== null" class="tabular">{{
                  line.quantity.toLocaleString('fr-FR')
                }}</span>
                <span v-else class="text-chene font-bold">Inconnue</span>
                · Montant :
                <span v-if="line.amount_ht !== null" class="tabular font-bold">{{
                  formatAmount(line.amount_ht) + ' HT'
                }}</span>
                <span v-else class="text-chene font-bold">Inconnu</span>
              </p>
            </li>
          </ul>
        </section>

        <section aria-labelledby="tva" class="flex flex-col gap-3">
          <h2 id="tva" class="text-xl font-bold">TVA</h2>
          <div :class="{ 'text-lg font-bold': t.tva.rate_pct.value !== null }">
            <KnownValue :known="t.tva.rate_pct" kind="rate" full />
          </div>
          <p v-if="t.tva.mention">{{ t.tva.mention }}</p>
          <p v-if="t.tva.rule_code" class="text-ardoise-claire">Règle : {{ t.tva.rule_code }}</p>
          <p v-if="t.tva.rate_pct.value !== null" class="text-ardoise-claire">
            {{
              t.tva.origin === 'calcul'
                ? 'Taux calculé par le système.'
                : 'Taux enregistré avec les données du devis.'
            }}
          </p>
          <ul v-if="t.tva.sources.length" class="text-ardoise-claire list-disc pl-5">
            <li v-for="source in t.tva.sources" :key="source">Source : {{ source }}</li>
          </ul>
        </section>
      </div>

      <div class="flex flex-col gap-8">
        <section aria-labelledby="chantier" class="flex flex-col gap-3">
          <h2 id="chantier" class="text-xl font-bold">Chantier</h2>
          <dl class="bg-surface border-trait rounded-control divide-trait divide-y border">
            <div
              v-for="key in chantierKeys"
              :key="key"
              class="flex flex-wrap items-center justify-between gap-x-4 px-4 py-2"
            >
              <dt>{{ CHANTIER_LABELS[key] }}</dt>
              <dd class="flex flex-wrap items-center gap-x-3 font-bold">
                <KnownValue
                  :known="t.chantier[key]"
                  :kind="key === 'age_logement_ans' ? 'number' : 'bool'"
                />
                <button
                  v-if="canCorrect && !isAsked(key)"
                  type="button"
                  class="text-cordeau min-h-touch px-1 font-bold underline"
                  :aria-label="`${editLabel(key)} : ${CHANTIER_LABELS[key]}`"
                  :aria-expanded="editing === key"
                  @click="editing = editing === key ? null : key"
                >
                  {{ editLabel(key) }}
                </button>
              </dd>
              <dd v-if="editing === key" class="w-full py-2">
                <MissingAnswer :missing="correction(key)" :busy="busy" :save="answer(key)" />
              </dd>
            </div>
          </dl>
        </section>

        <section aria-labelledby="emails" class="flex flex-col gap-3">
          <h2 id="emails" class="text-xl font-bold">Emails</h2>
          <StateBlock v-if="!t.emails.length" kind="empty" title="Aucun email pour ce ticket" />
          <ul v-else class="flex flex-col gap-2">
            <li v-for="email in t.emails" :key="email.id">
              <RouterLink
                :to="`/emails/${email.id}`"
                class="bg-surface border-trait rounded-control min-h-touch-lg flex flex-col gap-1 border p-4"
              >
                <span class="font-bold">{{ EMAIL_KIND_LABELS[email.kind] }}</span>
                <span>{{ email.subject }}</span>
                <span><EmailStatusBadge :status="email.status" /></span>
              </RouterLink>
            </li>
          </ul>
        </section>

        <section aria-labelledby="historique" class="flex flex-col gap-3">
          <h2 id="historique" class="text-xl font-bold">Historique</h2>
          <StateBlock v-if="!t.history.length" kind="empty" title="Rien dans l’historique" />
          <ol v-else class="bg-surface border-trait rounded-control divide-trait divide-y border">
            <li v-for="(h, i) in t.history" :key="i" class="p-4">
              <p class="text-ardoise-claire">
                {{ formatDateTime(h.at) }} · {{ ACTOR_LABELS[h.actor] }}
              </p>
              <p>{{ h.text }}</p>
              <RouterLink
                v-if="h.email_id"
                :to="`/emails/${h.email_id}`"
                class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
              >
                Voir l’email
              </RouterLink>
            </li>
          </ol>
        </section>
      </div>
    </div>
  </div>
</template>
