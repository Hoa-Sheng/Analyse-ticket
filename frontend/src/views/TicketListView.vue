<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getTickets, type Step, type TicketPage } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import FormField from '@/components/FormField.vue'
import IssueTags from '@/components/IssueTags.vue'
import KnownValue from '@/components/KnownValue.vue'
import StateBlock from '@/components/StateBlock.vue'
import StepBadge from '@/components/StepBadge.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { useRequest } from '@/composables/useRequest'
import { ISSUE_LABELS, STEP_LABELS } from '@/constants/labels'
import { formatOverdue } from '@/utils/format'
import {
  PAGE_SIZE,
  parseFilters,
  toApiFilter,
  toRouteQuery,
  type ListFilters,
} from '@/utils/ticketFilters'

const SEARCH_PAUSE_MS = 300
const wide = window.matchMedia('(min-width: 1024px)').matches // filtres ouverts sur grand écran

usePageTitle('Tickets')
const route = useRoute()
const router = useRouter()
const tickets = useRequest<TicketPage>()

const filters = computed(() => parseFilters(route.query))
const load = () => tickets.run((signal) => getTickets(toApiFilter(filters.value), signal))
watch(() => route.query, load, { immediate: true })

/** Écrit les filtres dans l'URL. Tout changement de filtre revient à la page 1. */
function update(change: Partial<ListFilters>, replace = false) {
  const next = { ...filters.value, ...change }
  if (!('page' in change)) next.page = 1
  router[replace ? 'replace' : 'push']({ query: toRouteQuery(next) })
}

// Recherche et client : les champs suivent la frappe, l'URL attend une courte pause.
const q = ref(filters.value.q)
const client = ref(filters.value.client)
// Un espace tapé en fin de mot n'est pas dans l'URL : on ne réécrit pas le champ pour ça.
watch(filters, (f) => {
  if (q.value.trim() !== f.q) q.value = f.q
  if (client.value.trim() !== f.client) client.value = f.client
})
let pause: ReturnType<typeof setTimeout> | undefined
watch([q, client], () => {
  clearTimeout(pause)
  pause = setTimeout(() => {
    const typed = { q: q.value.trim(), client: client.value.trim() }
    if (typed.q !== filters.value.q || typed.client !== filters.value.client) update(typed, true)
  }, SEARCH_PAUSE_MS)
})
onBeforeUnmount(() => clearTimeout(pause))

function toggleStep(step: Step) {
  const current = filters.value.step
  update({ step: current.includes(step) ? current.filter((s) => s !== step) : [...current, step] })
}

const active = computed(() => {
  const f = filters.value
  const chips: { key: string; label: string; clear: Partial<ListFilters> }[] = []
  for (const s of f.step)
    chips.push({
      key: `step-${s}`,
      label: `Étape : ${STEP_LABELS[s]}`,
      clear: { step: f.step.filter((x) => x !== s) },
    })
  if (f.client) chips.push({ key: 'client', label: `Client : ${f.client}`, clear: { client: '' } })
  if (f.q) chips.push({ key: 'q', label: `Recherche : ${f.q}`, clear: { q: '' } })
  if (f.overdue)
    chips.push({ key: 'overdue', label: 'Retards seulement', clear: { overdue: false } })
  if (f.issue) {
    const label = ISSUE_LABELS[f.issue as keyof typeof ISSUE_LABELS] ?? f.issue
    chips.push({ key: 'issue', label: `À vérifier : ${label}`, clear: { issue: '' } })
  }
  return chips
})

const pages = computed(() => Math.max(1, Math.ceil((tickets.data.value?.total ?? 0) / PAGE_SIZE)))
const clearAll = () => router.push({ query: filters.value.sort === 'date' ? { sort: 'date' } : {} })
const STEPS = Object.keys(STEP_LABELS) as Step[]
</script>

<template>
  <div class="flex flex-col gap-5">
    <h1 class="text-2xl font-bold">Tickets</h1>

    <form class="flex flex-col gap-4" role="search" @submit.prevent>
      <FormField id="recherche" label="Rechercher" required>
        <template #default="slot">
          <input :id="slot.id" v-model="q" class="field-control" type="search" autocomplete="off" />
        </template>
      </FormField>
      <details :open="wide" class="bg-surface border-trait rounded-control border">
        <summary class="min-h-touch flex cursor-pointer items-center px-3 font-bold">
          Filtres et tri
        </summary>
        <div class="flex flex-col gap-4 px-3 pb-3 lg:grid lg:grid-cols-2">
          <FormField id="client" label="Client" required>
            <template #default="slot">
              <input :id="slot.id" v-model="client" class="field-control" autocomplete="off" />
            </template>
          </FormField>
          <fieldset class="order-1 flex flex-col gap-1 lg:col-span-2">
            <legend class="font-bold">Étape</legend>
            <div class="flex flex-col lg:flex-row lg:flex-wrap lg:gap-x-6">
              <label v-for="s in STEPS" :key="s" class="min-h-touch flex items-center gap-3">
                <input
                  type="checkbox"
                  class="size-5"
                  :checked="filters.step.includes(s)"
                  @change="toggleStep(s)"
                />
                {{ STEP_LABELS[s] }}
              </label>
            </div>
          </fieldset>
          <label class="min-h-touch order-1 flex items-center gap-3 lg:col-span-2">
            <input
              type="checkbox"
              class="size-5"
              :checked="filters.overdue"
              @change="update({ overdue: !filters.overdue })"
            />
            Retards seulement
          </label>
          <FormField id="tri" label="Trier par" required>
            <template #default="slot">
              <select
                :id="slot.id"
                class="field-control"
                :value="filters.sort"
                @change="
                  update({
                    sort:
                      ($event.target as HTMLSelectElement).value === 'date' ? 'date' : 'urgence',
                  })
                "
              >
                <option value="urgence">Les plus urgents d’abord</option>
                <option value="date">Les plus récents d’abord</option>
              </select>
            </template>
          </FormField>
        </div>
      </details>
    </form>

    <ul v-if="active.length" class="flex flex-wrap items-center gap-2" aria-label="Filtres actifs">
      <li v-for="chip in active" :key="chip.key">
        <button
          type="button"
          class="bg-cordeau-pale text-ardoise border-cordeau rounded-badge min-h-touch inline-flex items-center gap-2 border px-3"
          :aria-label="`Retirer le filtre : ${chip.label}`"
          @click="update(chip.clear)"
        >
          {{ chip.label }}
          <svg
            class="size-4"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="3"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </li>
      <li>
        <button
          type="button"
          class="text-cordeau min-h-touch px-2 font-bold underline"
          @click="clearAll"
        >
          Tout effacer
        </button>
      </li>
    </ul>

    <StateBlock
      v-if="tickets.loading.value && !tickets.data.value"
      kind="loading"
      title="Chargement des tickets"
    />
    <ErrorBlock
      v-else-if="tickets.error.value"
      :message="tickets.error.value.message"
      @retry="load"
    />

    <template v-else-if="tickets.data.value">
      <StateBlock
        v-if="!tickets.data.value.items.length && tickets.data.value.total"
        kind="empty"
        title="Cette page n’existe pas"
        :text="`La liste s’arrête à la page ${pages}.`"
      >
        <template #action>
          <BaseButton variant="secondary" @click="update({ page: 1 })"
            >Revenir à la première page</BaseButton
          >
        </template>
      </StateBlock>
      <StateBlock
        v-else-if="!tickets.data.value.items.length"
        kind="empty"
        title="Aucun ticket ne correspond"
        :text="
          active.length
            ? 'Retire un filtre pour en voir plus.'
            : 'Il n’y a aucun ticket pour l’instant.'
        "
      >
        <template v-if="active.length" #action>
          <BaseButton variant="secondary" @click="clearAll">Tout effacer</BaseButton>
        </template>
      </StateBlock>

      <template v-else>
        <p aria-live="polite" class="text-ardoise-claire">
          {{ tickets.data.value.total }} {{ tickets.data.value.total > 1 ? 'tickets' : 'ticket' }}
        </p>

        <ul class="flex flex-col gap-2 lg:hidden">
          <li v-for="t in tickets.data.value.items" :key="t.id">
            <RouterLink
              :to="`/tickets/${t.id}`"
              class="bg-surface border-trait rounded-control min-h-touch-lg flex flex-col gap-1 border p-4"
            >
              <span class="font-bold">{{ t.client.name }}</span>
              <span>{{ t.subject }}</span>
              <span class="flex flex-wrap items-center gap-2">
                <StepBadge :step="t.step" />
                <span v-if="t.overdue_days !== null" class="text-crayon font-bold">{{
                  formatOverdue(t.overdue_days)
                }}</span>
              </span>
              <IssueTags :issues="t.issues" />
              <span><KnownValue :known="t.amount_ht" kind="amount" /></span>
              <span v-if="t.next_action" class="text-cordeau font-bold">{{
                t.next_action.label
              }}</span>
            </RouterLink>
          </li>
        </ul>

        <table class="bg-surface border-trait hidden w-full border text-left lg:table">
          <caption class="sr-only">
            Liste des tickets
          </caption>
          <thead>
            <tr class="border-trait border-b">
              <th scope="col" class="p-3">Client</th>
              <th scope="col" class="p-3">Objet</th>
              <th scope="col" class="p-3">Étape</th>
              <th scope="col" class="p-3">Date</th>
              <th scope="col" class="p-3 text-right whitespace-nowrap">Montant HT</th>
              <th scope="col" class="p-3">Prochaine action</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="t in tickets.data.value.items"
              :key="t.id"
              class="border-trait border-b align-top"
            >
              <th scope="row" class="p-3 font-bold">
                <RouterLink :to="`/tickets/${t.id}`" class="text-cordeau underline">{{
                  t.client.name
                }}</RouterLink>
              </th>
              <td class="p-3">
                {{ t.subject }}
                <IssueTags :issues="t.issues" class="mt-1" />
              </td>
              <td class="p-3">
                <StepBadge :step="t.step" />
                <p v-if="t.overdue_days !== null" class="text-crayon mt-1 font-bold">
                  {{ formatOverdue(t.overdue_days) }}
                </p>
              </td>
              <td class="p-3"><KnownValue :known="t.date" kind="date" /></td>
              <td class="p-3 text-right whitespace-nowrap">
                <KnownValue :known="t.amount_ht" kind="amount" bare />
              </td>
              <td class="p-3">{{ t.next_action?.label }}</td>
            </tr>
          </tbody>
        </table>

        <nav
          v-if="pages > 1"
          aria-label="Pages"
          class="flex flex-wrap items-center justify-between gap-3"
        >
          <BaseButton
            variant="secondary"
            :disabled="filters.page <= 1"
            @click="update({ page: filters.page - 1 })"
            >Page précédente</BaseButton
          >
          <span>Page {{ filters.page }} sur {{ pages }}</span>
          <BaseButton
            variant="secondary"
            :disabled="filters.page >= pages"
            @click="update({ page: filters.page + 1 })"
            >Page suivante</BaseButton
          >
        </nav>
      </template>
    </template>
  </div>
</template>
