<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getTickets, type Step, type TicketPage } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import BasePanel from '@/components/BasePanel.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import FormField from '@/components/FormField.vue'
import IssueTags from '@/components/IssueTags.vue'
import KnownValue from '@/components/KnownValue.vue'
import StateBlock from '@/components/StateBlock.vue'
import PageHeader from '@/components/PageHeader.vue'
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

// Téléphone : les filtres autres que la recherche sont repliés. Ordinateur : toujours affichés.
const filtersOpen = ref(false)
const hiddenCount = computed(() => active.value.filter((c) => c.key !== 'q').length)

/** Toute la ligne ouvre le ticket ; le lien du client reste le point d'entrée au clavier. */
function openTicket(id: number, event: MouseEvent) {
  if ((event.target as HTMLElement).closest('a, button')) return
  // Copier du texte ou faire Ctrl+clic ne doit pas quitter la liste.
  if (event.ctrlKey || event.metaKey || getSelection()?.toString()) return
  router.push(`/tickets/${id}`)
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <PageHeader title="Tickets">
      <template #meta>
        <p v-if="tickets.data.value" aria-live="polite" class="text-ardoise-claire tabular">
          {{ tickets.data.value.total }} {{ tickets.data.value.total > 1 ? 'tickets' : 'ticket' }}
        </p>
      </template>
    </PageHeader>

    <BasePanel title="Liste des tickets" title-hidden flush>
      <form
        class="border-trait flex flex-col gap-3 p-4 lg:grid lg:grid-cols-[1fr_14rem_14rem] lg:gap-x-3 lg:gap-y-3"
        :class="{ 'border-b': tickets.data.value?.items.length }"
        role="search"
        @submit.prevent
      >
        <FormField id="recherche" label="Rechercher" required>
          <template #default="slot">
            <input
              :id="slot.id"
              v-model="q"
              class="field-control"
              type="search"
              autocomplete="off"
            />
          </template>
        </FormField>
        <button
          type="button"
          class="min-h-touch rounded-control border-ardoise-claire bg-surface flex items-center justify-between gap-3 border px-3 font-bold lg:hidden"
          aria-controls="filtres"
          :aria-expanded="filtersOpen"
          @click="filtersOpen = !filtersOpen"
        >
          <span>Filtres et tri</span>
          <span v-if="hiddenCount" class="text-ardoise-claire font-normal">
            {{ `${hiddenCount} ${hiddenCount > 1 ? 'actifs' : 'actif'}` }}
          </span>
        </button>
        <div
          id="filtres"
          class="flex-col gap-3 lg:contents"
          :class="filtersOpen ? 'flex' : 'hidden lg:contents'"
        >
          <FormField id="client" label="Client" required>
            <template #default="slot">
              <input :id="slot.id" v-model="client" class="field-control" autocomplete="off" />
            </template>
          </FormField>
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
          <div
            class="flex flex-col gap-3 lg:col-span-3 lg:flex-row lg:items-center lg:justify-between"
          >
            <fieldset class="flex flex-col gap-1.5 lg:flex-row lg:flex-wrap lg:items-center">
              <legend class="font-bold lg:float-left lg:mr-3 lg:mb-0">Étape</legend>
              <div class="flex flex-wrap gap-2">
                <label
                  v-for="s in STEPS"
                  :key="s"
                  class="group min-h-touch rounded-control border-ardoise-claire bg-surface hover:bg-craie has-checked:border-ardoise has-checked:bg-ardoise has-checked:text-surface has-focus-visible:outline-cordeau relative inline-flex cursor-pointer items-center gap-1.5 border px-3 has-focus-visible:outline-3 has-focus-visible:outline-offset-2 lg:min-h-9"
                >
                  <input
                    type="checkbox"
                    class="absolute inset-0 size-full cursor-pointer opacity-0"
                    :checked="filters.step.includes(s)"
                    @change="toggleStep(s)"
                  />
                  <svg
                    class="hidden size-4 group-has-checked:block"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="3"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M4 12l5 5L20 6" />
                  </svg>
                  {{ STEP_LABELS[s] }}
                </label>
              </div>
            </fieldset>
            <label
              class="group min-h-touch rounded-control border-ardoise-claire bg-surface hover:bg-craie has-checked:border-crayon has-checked:bg-crayon has-checked:text-surface has-focus-visible:outline-cordeau relative inline-flex shrink-0 cursor-pointer items-center gap-1.5 self-start border whitespace-nowrap lg:self-end px-3 has-focus-visible:outline-3 has-focus-visible:outline-offset-2 lg:min-h-9"
            >
              <input
                type="checkbox"
                class="absolute inset-0 size-full cursor-pointer opacity-0"
                :checked="filters.overdue"
                @change="update({ overdue: !filters.overdue })"
              />
              <svg
                class="hidden size-4 group-has-checked:block"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="3"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
              >
                <path d="M4 12l5 5L20 6" />
              </svg>
              Retards seulement
            </label>
          </div>
        </div>

        <ul
          v-if="active.length"
          class="flex flex-wrap items-center gap-2 lg:col-span-3"
          :class="{ 'lg:hidden': !filters.issue }"
          aria-label="Filtres actifs"
        >
          <li v-for="chip in active" :key="chip.key" :class="{ 'lg:hidden': chip.key !== 'issue' }">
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
      </form>

      <template v-if="tickets.data.value?.items.length && !tickets.error.value">
        <ul class="divide-trait divide-y xl:hidden">
          <li v-for="t in tickets.data.value.items" :key="t.id">
            <RouterLink
              :to="`/tickets/${t.id}`"
              class="min-h-touch-lg hover:bg-craie flex flex-col gap-1 px-4 py-3"
            >
              <span class="flex flex-wrap items-baseline justify-between gap-x-3">
                <span class="min-w-0 font-bold wrap-anywhere">{{ t.client.name }}</span>
                <span class="tabular font-bold whitespace-nowrap">
                  <KnownValue :known="t.amount_ht" kind="amount" />
                </span>
              </span>
              <span class="line-clamp-2">{{ t.subject }}</span>
              <span class="flex flex-wrap items-center gap-x-3 gap-y-1">
                <StepBadge :step="t.step" />
                <span v-if="t.overdue_days !== null" class="text-crayon font-bold">{{
                  formatOverdue(t.overdue_days)
                }}</span>
              </span>
              <IssueTags :issues="t.issues" />
              <span v-if="t.next_action" class="text-cordeau-fonce font-bold">{{
                t.next_action.label
              }}</span>
            </RouterLink>
          </li>
        </ul>

        <table class="hidden w-full text-left xl:table">
          <caption class="sr-only">
            Liste des tickets
          </caption>
          <thead class="bg-craie text-ardoise-claire border-trait border-b text-xs">
            <tr>
              <th scope="col" class="px-4 py-1.5 font-bold">Client</th>
              <th scope="col" class="px-3 py-1.5 font-bold">Objet</th>
              <th scope="col" class="px-3 py-1.5 font-bold">Étape</th>
              <th scope="col" class="px-3 py-1.5 font-bold">Date</th>
              <th scope="col" class="px-3 py-1.5 text-right font-bold whitespace-nowrap">
                Montant HT
              </th>
              <th scope="col" class="px-4 py-1.5 font-bold whitespace-nowrap">Prochaine action</th>
            </tr>
          </thead>
          <tbody class="divide-trait divide-y">
            <tr
              v-for="t in tickets.data.value.items"
              :key="t.id"
              class="hover:bg-craie focus-within:bg-craie h-14 cursor-pointer"
              @click="openTicket(t.id, $event)"
            >
              <th scope="row" class="max-w-52 px-4 py-1.5 text-left align-middle font-bold">
                <RouterLink
                  :to="`/tickets/${t.id}`"
                  class="text-cordeau-fonce line-clamp-2 leading-5 hover:underline focus-visible:underline"
                  >{{ t.client.name }}</RouterLink
                >
              </th>
              <td class="px-3 py-1.5 align-middle">
                <span class="line-clamp-2 leading-5">{{ t.subject }}</span>
              </td>
              <td class="px-3 py-1.5 align-middle whitespace-nowrap">
                <StepBadge :step="t.step" />
                <p v-if="t.overdue_days !== null" class="text-crayon text-xs font-bold">
                  {{ formatOverdue(t.overdue_days) }}
                </p>
              </td>
              <td class="tabular px-3 py-1.5 align-middle whitespace-nowrap">
                <KnownValue :known="t.date" kind="date" />
              </td>
              <td class="px-3 py-1.5 text-right align-middle whitespace-nowrap">
                <span class="tabular block leading-5 font-bold"
                  ><KnownValue :known="t.amount_ht" kind="amount" bare
                /></span>
                <IssueTags :issues="t.issues" class="justify-end" />
              </td>
              <td class="px-4 py-1.5 align-middle whitespace-nowrap">{{ t.next_action?.label }}</td>
            </tr>
          </tbody>
        </table>

        <nav
          v-if="pages > 1"
          aria-label="Pages"
          class="border-trait flex flex-wrap items-center justify-between gap-3 border-t px-4 py-3"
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
    </BasePanel>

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
    <template v-else-if="tickets.data.value && !tickets.data.value.items.length">
      <StateBlock
        v-if="tickets.data.value.total"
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
        v-else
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
    </template>
  </div>
</template>
