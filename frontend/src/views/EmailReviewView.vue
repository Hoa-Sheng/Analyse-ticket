<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import BaseButton from '@/components/BaseButton.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import EmailStatusBadge from '@/components/EmailStatusBadge.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import FormField from '@/components/FormField.vue'
import KnownValue from '@/components/KnownValue.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useEmailReview } from '@/composables/useEmailReview'
import { usePageTitle } from '@/composables/usePageTitle'
import { EMAIL_KIND_LABELS } from '@/constants/labels'
import { useMetaStore } from '@/stores/meta'
import { formatAmount, formatDateTime } from '@/utils/format'

const props = defineProps<{ id: string }>()
const r = useEmailReview(Number(props.id))
const meta = useMetaStore()

usePageTitle(() => (r.email.value ? `Relire : ${r.email.value.subject}` : 'Relire un email'))
onMounted(r.load)

const confirmOpen = ref(false)
const cancelOpen = ref(false)
const leaveOpen = ref(false)
let leaveAnswer: ((ok: boolean) => void) | null = null

const SEND_WARNING = {
  simulation: 'L’envoi est simulé : aucun email ne part vraiment.',
  smtp: 'Un email envoyé ne se reprend pas.',
  inconnu: 'Le mode d’envoi n’a pas pu être lu : considère que l’email part vraiment.',
}
const recipient = computed(() => r.email.value?.recipient ?? '')

const confirmText = computed(() => {
  const amount = r.email.value?.amount_ht.value
  const price = amount == null ? 'inconnu' : `${formatAmount(amount)} HT`
  const end = SEND_WARNING[meta.meta?.email_mode ?? 'inconnu']
  // Une demande d'information ne contient pas de prix.
  const amountText = r.email.value?.kind === 'demande_info' ? '' : ` Montant : ${price}.`
  return `Destinataire : ${recipient.value}.${amountText} ${end}`
})

const missingText = computed(() => ({
  subject: r.form.subject.trim() ? undefined : 'Écris un objet.',
  body: r.form.body.trim() ? undefined : 'Écris un message.',
}))
const incomplete = computed(() => Boolean(missingText.value.subject ?? missingText.value.body))

async function confirmCancel() {
  await r.cancel()
  cancelOpen.value = false
}

async function confirmSend() {
  await r.send()
  confirmOpen.value = false
}

// Quitter avec un texte non enregistré : on demande avant.
onBeforeRouteLeave(() => {
  if (!r.dirty.value) return true
  leaveOpen.value = true
  return new Promise<boolean>((resolve) => (leaveAnswer = resolve))
})
function answerLeave(ok: boolean) {
  leaveOpen.value = false
  leaveAnswer?.(ok)
  leaveAnswer = null
}
const warnClose = (event: BeforeUnloadEvent) => {
  if (r.dirty.value) event.preventDefault()
}
window.addEventListener('beforeunload', warnClose)
onBeforeUnmount(() => window.removeEventListener('beforeunload', warnClose))
</script>

<template>
  <StateBlock v-if="r.loading.value" kind="loading" title="Chargement de l’email" />
  <StateBlock
    v-else-if="r.loadError.value?.status === 404"
    kind="empty"
    title="Cet email n’existe pas"
    text="Il a peut-être été supprimé, ou le lien est faux."
  >
    <template #action>
      <RouterLink
        to="/emails"
        class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
        >Voir les emails</RouterLink
      >
    </template>
  </StateBlock>
  <ErrorBlock v-else-if="r.loadError.value" :message="r.loadError.value.message" @retry="r.load" />

  <div v-else-if="r.email.value" class="flex flex-col gap-6">
    <header class="flex flex-col items-start gap-2">
      <RouterLink
        :to="`/tickets/${r.email.value.ticket_id}`"
        class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
      >
        Voir le ticket
      </RouterLink>
      <h1 class="text-2xl font-bold">{{ EMAIL_KIND_LABELS[r.email.value.kind] }}</h1>
      <p><EmailStatusBadge :status="r.email.value.status" /></p>
    </header>

    <StateBlock
      v-if="r.email.value.status === 'envoye'"
      kind="empty"
      :title="r.email.value.simulated ? 'Envoi simulé : aucun email n’est parti' : 'Email envoyé'"
      :text="
        (r.alreadySent.value ? 'Cet email était déjà envoyé, rien n’a été renvoyé. ' : '') +
        (r.email.value.sent_at ? `Le ${formatDateTime(r.email.value.sent_at)}.` : '')
      "
    />
    <StateBlock
      v-else-if="r.email.value.status === 'echec'"
      kind="error"
      title="L’envoi a échoué"
      :text="`${r.email.value.error ?? ''} Relis l’email, puis valide-le de nouveau pour l’envoyer.`"
    />
    <StateBlock
      v-else-if="r.email.value.status === 'annule'"
      kind="empty"
      title="Cet email est annulé"
      text="Il ne peut plus être modifié."
    />

    <section
      v-if="r.stale.value"
      role="alert"
      class="border-chene bg-chene-pale rounded-control flex flex-col gap-3 border-2 p-4"
    >
      <h2 class="text-lg font-bold">Cet email a changé ailleurs</h2>
      <p>Ce que tu as tapé est encore là. Choisis ce que tu veux garder.</p>
      <div class="flex flex-col gap-2 sm:flex-row">
        <BaseButton @click="r.reload(true)">Recharger et garder ma saisie</BaseButton>
        <BaseButton variant="secondary" @click="r.reload(false)">
          Recharger et perdre ma saisie
        </BaseButton>
      </div>
    </section>
    <StateBlock
      v-else-if="r.actionError.value"
      kind="error"
      title="Ça n’a pas marché"
      :text="`${r.actionError.value.message} Ta saisie est gardée.`"
    />

    <section
      v-if="r.editable.value && r.alerts.value.length"
      aria-labelledby="alertes"
      class="flex flex-col gap-2"
    >
      <h2 id="alertes" class="text-lg font-bold">À vérifier</h2>
      <ul class="flex flex-col gap-2">
        <li
          v-for="alert in r.alerts.value"
          :key="alert.code"
          class="rounded-control border-l-4 p-3"
          :class="
            alert.level === 'bloquant'
              ? 'border-crayon bg-crayon-pale'
              : 'border-chene bg-chene-pale'
          "
        >
          <span class="font-bold">{{
            alert.level === 'bloquant' ? 'Bloquant : ' : 'Attention : '
          }}</span>
          {{ alert.text }}
        </li>
      </ul>
    </section>

    <form
      id="email-form"
      class="bg-surface border-trait rounded-control flex flex-col gap-5 border p-4"
      @submit.prevent="r.save"
    >
      <dl v-if="!r.editable.value" class="flex flex-col gap-4">
        <div>
          <dt class="font-bold">Destinataire</dt>
          <dd>{{ r.email.value.recipient ?? 'Aucun' }}</dd>
        </div>
        <div>
          <dt class="font-bold">Objet</dt>
          <dd>{{ r.email.value.subject }}</dd>
        </div>
        <div>
          <dt class="font-bold">Message</dt>
          <dd class="whitespace-pre-wrap">{{ r.email.value.body }}</dd>
        </div>
      </dl>
      <template v-else>
        <FormField id="destinataire" label="Destinataire" required>
          <template #default="slot">
            <input
              :id="slot.id"
              v-model="r.form.recipient"
              class="field-control"
              type="email"
              autocomplete="off"
            />
          </template>
        </FormField>
        <FormField id="objet" label="Objet" required :error="missingText.subject">
          <template #default="slot">
            <input
              :id="slot.id"
              v-model="r.form.subject"
              class="field-control"
              maxlength="300"
              :aria-describedby="slot.describedby"
              :aria-invalid="slot.invalid"
            />
          </template>
        </FormField>
        <FormField id="corps" label="Message" required :error="missingText.body">
          <template #default="slot">
            <textarea
              :id="slot.id"
              v-model="r.form.body"
              class="field-control field-sizing-content min-h-40 py-2"
              maxlength="20000"
              :aria-describedby="slot.describedby"
              :aria-invalid="slot.invalid"
            />
          </template>
        </FormField>
      </template>

      <dl
        v-if="r.email.value.kind !== 'demande_info'"
        class="grid grid-cols-1 gap-4 sm:grid-cols-2"
      >
        <div>
          <dt class="font-bold">Montant</dt>
          <dd><KnownValue :known="r.email.value.amount_ht" kind="amount" full /></dd>
        </div>
        <div>
          <dt class="font-bold">TVA</dt>
          <dd><KnownValue :known="r.email.value.tva_pct" kind="rate" full /></dd>
        </div>
        <div v-if="r.email.value.sources.length" class="sm:col-span-2">
          <dt class="font-bold">Sources</dt>
          <dd>
            <ul class="list-disc pl-5">
              <li v-for="source in r.email.value.sources" :key="source">{{ source }}</li>
            </ul>
          </dd>
        </div>
      </dl>

      <p
        v-if="r.email.value.status === 'valide' && r.dirty.value"
        class="border-chene bg-chene-pale rounded-control border-l-4 p-3 font-bold"
      >
        Si tu enregistres, la validation est annulée. Tu devras valider à nouveau.
      </p>
      <p
        v-if="r.validationCancelled.value"
        role="status"
        class="border-chene bg-chene-pale rounded-control border-l-4 p-3 font-bold"
      >
        Tu as modifié un email validé : la validation est annulée. Valide-le à nouveau avant de
        l’envoyer.
      </p>
      <p v-if="r.dirty.value" class="text-chene font-bold">
        Tu as des modifications non enregistrées. Enregistre-les avant de valider.
      </p>
      <p
        v-if="r.editable.value && r.primary.value === 'validate' && r.blocking.value.length"
        class="text-crayon font-bold"
      >
        Tu ne peux pas valider tant qu’une alerte bloquante reste.
      </p>
      <div v-if="r.canCancel.value">
        <BaseButton
          variant="secondary"
          :disabled="Boolean(r.busy.value)"
          @click="cancelOpen = true"
        >
          Annuler cet email
        </BaseButton>
      </div>
    </form>

    <div
      v-if="r.primary.value"
      class="bg-craie border-ardoise sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] -mx-4 -mb-2 border-t-2 px-4 py-3 lg:static lg:m-0 lg:border-0 lg:p-0"
    >
      <BaseButton
        v-if="r.primary.value === 'save'"
        type="submit"
        form="email-form"
        class="w-full lg:w-auto"
        :disabled="incomplete"
        :loading="r.busy.value === 'save'"
      >
        Enregistrer mes modifications
      </BaseButton>
      <BaseButton
        v-else-if="r.primary.value === 'validate'"
        class="w-full lg:w-auto"
        :disabled="!r.canValidate.value"
        :loading="r.busy.value === 'validate'"
        @click="r.validate"
      >
        Valider cet email
      </BaseButton>
      <BaseButton
        v-else
        class="w-full lg:w-auto"
        :loading="r.busy.value === 'send'"
        @click="confirmOpen = true"
      >
        Envoyer à {{ recipient }}
      </BaseButton>
    </div>

    <ConfirmDialog
      v-model="cancelOpen"
      title="Annuler cet email ?"
      text="Il ne pourra plus être modifié ni envoyé."
      confirm-label="Annuler cet email"
      cancel-label="Garder l’email"
      danger
      :loading="r.busy.value === 'cancel'"
      @confirm="confirmCancel"
    />

    <ConfirmDialog
      v-model="confirmOpen"
      title="Envoyer cet email ?"
      :text="confirmText"
      :confirm-label="`Envoyer à ${recipient}`"
      :loading="r.busy.value === 'send'"
      @confirm="confirmSend"
    />
  </div>

  <ConfirmDialog
    v-model="leaveOpen"
    title="Quitter sans enregistrer ?"
    text="Ce que tu as modifié dans cet email sera perdu."
    confirm-label="Quitter sans enregistrer"
    cancel-label="Rester sur l’email"
    danger
    @confirm="answerLeave(true)"
    @update:model-value="(open) => !open && leaveAnswer && answerLeave(false)"
  />
</template>
