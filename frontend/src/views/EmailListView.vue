<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { getEmails, type EmailStatus, type EmailSummary } from '@/api'
import BasePanel from '@/components/BasePanel.vue'
import EmailStatusBadge from '@/components/EmailStatusBadge.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import PageHeader from '@/components/PageHeader.vue'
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
    <PageHeader
      title="Emails"
      subtitle="Les emails préparés pour tes clients : relis, valide, puis confirme l’envoi."
    />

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
    <BasePanel v-else-if="!groups.length" title="Aucun email pour l’instant">
      <div class="flex max-w-prose flex-col gap-3">
        <p>
          Un email se prépare depuis la fiche d’un ticket : envoi du devis, relance ou demande
          d’information. Rien ne part sans que tu l’aies relu, validé, puis confirmé.
        </p>
        <p>
          Pour commencer, regarde les devis envoyés qui restent sans réponse : ils sont à relancer.
        </p>
        <p>
          <RouterLink
            to="/tickets?overdue=true"
            class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
            >Voir les tickets à relancer</RouterLink
          >
        </p>
      </div>
    </BasePanel>

    <template v-else>
      <BasePanel
        v-for="group in groups"
        :key="group.status"
        :title="group.title"
        :count="group.items.length"
        flush
      >
        <table class="block w-full text-left lg:table lg:table-fixed">
          <thead class="sr-only lg:table-header-group lg:not-sr-only">
            <tr class="text-ardoise-claire border-trait lg:table-row lg:border-b">
              <th scope="col" class="w-[34%] px-4 py-2 font-normal">Objet</th>
              <th scope="col" class="w-[16%] px-4 py-2 font-normal">Type</th>
              <th scope="col" class="w-[22%] px-4 py-2 font-normal">Destinataire</th>
              <th scope="col" class="w-[12%] px-4 py-2 font-normal">État</th>
              <th scope="col" class="w-[16%] px-4 py-2 font-normal">Envoi</th>
            </tr>
          </thead>
          <tbody class="block lg:table-row-group">
            <tr
              v-for="email in group.items"
              :key="email.id"
              class="border-trait relative flex flex-col gap-1 border-b px-4 py-3 last:border-b-0 hover:bg-craie lg:table-row lg:p-0"
            >
              <td class="block lg:table-cell lg:px-4 lg:py-3">
                <RouterLink
                  :to="`/emails/${email.id}`"
                  class="text-cordeau font-bold break-words underline after:absolute after:inset-0"
                  >{{ email.subject }}</RouterLink
                >
              </td>
              <td class="block lg:table-cell lg:px-4 lg:py-3">
                {{ EMAIL_KIND_LABELS[email.kind] }}
              </td>
              <td class="block wrap-anywhere lg:table-cell lg:px-4 lg:py-3">
                <template v-if="email.recipient">{{ email.recipient }}</template>
                <span v-else class="text-chene font-bold">Destinataire à saisir</span>
              </td>
              <td class="block lg:table-cell lg:px-4 lg:py-3">
                <EmailStatusBadge :status="email.status" />
              </td>
              <td class="text-ardoise-claire block lg:table-cell lg:px-4 lg:py-3">
                <template v-if="email.sent_at">
                  {{ email.simulated ? 'Envoi simulé le' : 'Envoyé le' }}
                  {{ formatDateTime(email.sent_at) }}
                </template>
                <template v-else>Pas encore envoyé</template>
              </td>
            </tr>
          </tbody>
        </table>
      </BasePanel>
    </template>
  </div>
</template>
