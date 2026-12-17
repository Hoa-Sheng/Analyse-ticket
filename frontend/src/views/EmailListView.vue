<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { getEmails, type EmailStatus, type EmailSummary } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import EmailStatusBadge from '@/components/EmailStatusBadge.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useRequest } from '@/composables/useRequest'
import { EMAIL_KIND_LABELS } from '@/constants/labels'
import { formatDateTime } from '@/utils/format'

// Ceux qui attendent Bruno d'abord.
const GROUPS: { status: EmailStatus; title: string }[] = [
  { status: 'brouillon', title: 'À relire et valider' },
  { status: 'echec', title: 'Envoi échoué' },
  { status: 'valide', title: 'Validés, prêts à partir' },
  { status: 'envoye', title: 'Envoyés' },
  { status: 'annule', title: 'Annulés' },
]

const emails = useRequest<EmailSummary[]>()
const load = () => emails.run(() => getEmails())
onMounted(load)

const groups = computed(() =>
  GROUPS.map((g) => ({
    ...g,
    items: (emails.data.value ?? []).filter((e) => e.status === g.status),
  })).filter((g) => g.items.length),
)
</script>

<template>
  <div class="flex flex-col gap-6">
    <h1 class="text-2xl font-bold">Emails</h1>

    <StateBlock
      v-if="emails.loading.value && !emails.data.value"
      kind="loading"
      title="Chargement des emails"
    />
    <ErrorBlock
      v-else-if="emails.error.value"
      :message="emails.error.value.message"
      @retry="load"
    />
    <StateBlock
      v-else-if="!groups.length"
      kind="empty"
      title="Aucun email pour l’instant"
      text="Ouvre un ticket pour préparer un envoi de devis, une relance ou une demande d’information."
    >
      <template #action>
        <BaseButton variant="secondary" @click="$router.push('/tickets')"
          >Voir les tickets</BaseButton
        >
      </template>
    </StateBlock>

    <template v-else>
      <section v-for="group in groups" :key="group.status" :aria-labelledby="`g-${group.status}`">
        <h2 :id="`g-${group.status}`" class="mb-2 text-lg font-bold">
          {{ group.title }} ({{ group.items.length }})
        </h2>
        <ul class="flex flex-col gap-2">
          <li v-for="email in group.items" :key="email.id">
            <RouterLink
              :to="`/emails/${email.id}`"
              class="bg-surface border-trait rounded-control flex min-h-touch-lg flex-col gap-1 border p-4"
            >
              <span class="font-bold break-words">{{ email.subject }}</span>
              <span class="wrap-anywhere">
                {{ EMAIL_KIND_LABELS[email.kind] }} pour
                <span v-if="email.recipient">{{ email.recipient }}</span>
                <span v-else class="text-chene font-bold">un destinataire à saisir</span>
              </span>
              <span class="flex flex-wrap items-center gap-2">
                <EmailStatusBadge :status="email.status" />
                <span v-if="email.sent_at" class="text-ardoise-claire">
                  {{ email.simulated ? 'Envoi simulé le' : 'Envoyé le' }}
                  {{ formatDateTime(email.sent_at) }}
                </span>
              </span>
            </RouterLink>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
