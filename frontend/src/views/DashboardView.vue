<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, useId } from 'vue'
import { getDashboard, type Dashboard, type TicketFilter, type TodoItem } from '@/api'
import BasePanel from '@/components/BasePanel.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import KnownValue from '@/components/KnownValue.vue'
import PageHeader from '@/components/PageHeader.vue'
import RevenueChart from '@/components/RevenueChart.vue'
import StepChart from '@/components/StepChart.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useRequest } from '@/composables/useRequest'
import { usePageTitle } from '@/composables/usePageTitle'
import { formatDate, formatNumber } from '@/utils/format'
import { filterToRouteQuery } from '@/utils/ticketFilters'

const VISIBLE_PER_GROUP = 3

const GROUP_TITLES: Record<TodoItem['kind'], string> = {
  email_a_valider: 'Emails à valider',
  devis_a_faire: 'Devis à faire',
  info_manquante: 'Informations manquantes',
  relance_en_retard: 'Relances en retard',
}
const FIGURE_KINDS = { devis: 'number', pct: 'rate', eur: 'amount' } as const

usePageTitle('Accueil')
const dashboard = useRequest<Dashboard>()
const load = () => dashboard.run((signal) => getDashboard(signal))
onMounted(load)
const issuesTitle = useId()

const expanded = reactive(new Set<string>())
/** Déplie le groupe et garde le clavier au bon endroit : sur la première ligne ajoutée. */
async function showAll(kind: string, event: MouseEvent) {
  const group = (event.currentTarget as HTMLElement).closest('section')
  expanded.add(kind)
  await nextTick()
  group?.querySelectorAll<HTMLElement>('li a')[VISIBLE_PER_GROUP]?.focus()
}
const todo = computed(() => dashboard.data.value?.todo ?? [])
// Seul calcul du front : regrouper par type, dans l'ordre où l'API les renvoie.
const groups = computed(() => {
  const byKind = new Map<TodoItem['kind'], TodoItem[]>()
  for (const item of todo.value) byKind.set(item.kind, [...(byKind.get(item.kind) ?? []), item])
  return [...byKind].map(([kind, items]) => ({
    kind,
    title: GROUP_TITLES[kind],
    items,
    shown: expanded.has(kind) ? items : items.slice(0, VISIBLE_PER_GROUP),
  }))
})
const total = computed(() => dashboard.data.value?.steps.reduce((sum, s) => sum + s.count, 0))
const issues = computed(() => dashboard.data.value?.data_issues.filter((i) => i.count > 0) ?? [])

const todoLink = (item: TodoItem) =>
  item.email_id === null ? `/tickets/${item.ticket_id}` : `/emails/${item.email_id}`
const ticketsLink = (filter: TicketFilter) => ({
  name: 'tickets',
  query: filterToRouteQuery(filter),
})
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHeader title="Accueil">
      <template #actions>
        <RouterLink to="/importer" class="btn btn-secondary">Importer des fichiers</RouterLink>
        <RouterLink to="/pre-devis" class="btn btn-primary">Préparer un pré-devis</RouterLink>
      </template>
    </PageHeader>

    <StateBlock
      v-if="dashboard.loading.value && !dashboard.data.value"
      kind="loading"
      title="Chargement de ta journée"
    />
    <ErrorBlock
      v-else-if="dashboard.error.value && !dashboard.data.value"
      :message="dashboard.error.value.message"
      @retry="load"
    />

    <template v-else-if="dashboard.data.value">
      <ErrorBlock
        v-if="dashboard.error.value"
        title="Les chiffres ne sont peut-être plus à jour"
        :message="dashboard.error.value.message"
        @retry="load"
      />

      <ul class="grid grid-cols-1 gap-4 md:grid-cols-3" aria-label="Chiffres clés">
        <li v-for="figure in dashboard.data.value.figures" :key="figure.key">
          <RouterLink
            :to="ticketsLink(figure.filter)"
            class="bg-surface border-trait rounded-panel hover:bg-craie flex h-full flex-col gap-1 border p-4"
          >
            <span class="text-ardoise-vive font-bold">{{ figure.label }}</span>
            <span class="text-2xl font-bold">
              <KnownValue :known="figure.value" :kind="FIGURE_KINDS[figure.unit]" />
            </span>
            <span v-if="figure.note ?? figure.value.missing" class="text-ardoise-claire">{{
              figure.note ?? figure.value.missing?.reason
            }}</span>
          </RouterLink>
        </li>
      </ul>

      <div class="grid grid-cols-1 gap-6 xl:grid-cols-2 xl:items-start">
        <BasePanel title="Avancement des devis" :count="total" flush>
          <StepChart :steps="dashboard.data.value.steps" />
        </BasePanel>
        <BasePanel title="Chiffre d’affaires prévisionnel par mois" flush>
          <RevenueChart
            :months="dashboard.data.value.revenue_by_month.items"
            :note="dashboard.data.value.revenue_by_month.note"
          />
        </BasePanel>
      </div>

      <div class="grid grid-cols-1 gap-6 xl:grid-cols-3 xl:items-start">
        <BasePanel title="À traiter maintenant" :count="todo.length" flush class="xl:col-span-2">
          <div v-if="!todo.length" class="p-4">
            <StateBlock
              flat
              kind="empty"
              title="Rien à traiter"
              text="Tous les devis avancent. Reviens plus tard."
            />
          </div>
          <div v-else class="divide-trait divide-y">
            <section v-for="group in groups" :key="group.kind" :aria-label="group.title">
              <h3
                class="bg-craie text-ardoise-vive flex items-baseline justify-between px-4 py-1 font-bold"
              >
                {{ group.title }}
                <span class="tabular">{{ group.items.length }}</span>
              </h3>
              <ul class="divide-trait divide-y">
                <li v-for="item in group.shown" :key="`${item.ticket_id}-${item.email_id}`">
                  <RouterLink
                    :to="todoLink(item)"
                    class="hover:bg-craie min-h-touch-lg flex flex-col px-4 py-2 lg:flex-row lg:items-center lg:gap-4"
                  >
                    <span class="flex min-w-0 grow flex-col">
                      <span class="font-bold">{{ item.title }}</span>
                      <span class="text-ardoise-vive">{{ item.detail }}</span>
                    </span>
                    <span class="text-cordeau shrink-0 font-bold lg:w-44 lg:text-right">
                      {{ item.action_label }}
                    </span>
                  </RouterLink>
                </li>
              </ul>
              <button
                v-if="group.items.length > VISIBLE_PER_GROUP && !expanded.has(group.kind)"
                type="button"
                class="text-cordeau hover:bg-craie border-trait min-h-touch-lg lg:min-h-touch w-full border-t px-4 text-left font-bold"
                @click="showAll(group.kind, $event)"
              >
                Voir les {{ group.items.length - VISIBLE_PER_GROUP }} autres
              </button>
            </section>
          </div>
        </BasePanel>

        <div class="flex flex-col gap-6">
          <BasePanel
            title="Les poses à venir"
            :count="dashboard.data.value.upcoming_jobs.items.length"
            flush
          >
            <ul
              v-if="dashboard.data.value.upcoming_jobs.items.length"
              class="divide-trait divide-y"
            >
              <li
                v-for="(job, i) in dashboard.data.value.upcoming_jobs.items"
                :key="i"
                class="px-4 py-2"
              >
                <p>
                  <span class="font-bold">{{ formatDate(job.day) }}</span> · {{ job.client }}
                </p>
                <p class="text-ardoise-vive">
                  {{ job.work }}, {{ job.place }}. {{ job.team }}, semaine {{ job.week
                  }}<template v-if="job.planned_hours !== null"
                    >, {{ formatNumber(job.planned_hours) }}&nbsp;h prévues</template
                  >.
                </p>
              </li>
            </ul>
            <div v-else class="p-4">
              <StateBlock
                flat
                kind="empty"
                title="Aucune pose à venir"
                :text="dashboard.data.value.upcoming_jobs.empty_reason ?? undefined"
              />
            </div>
          </BasePanel>

          <section :aria-labelledby="issuesTitle" class="flex flex-col gap-2">
            <h2 :id="issuesTitle" class="font-bold">Données à vérifier</h2>
            <ul v-if="issues.length" class="flex flex-wrap gap-2">
              <li v-for="issue in issues" :key="issue.kind">
                <RouterLink
                  :to="ticketsLink(issue.filter)"
                  class="bg-surface border-trait rounded-control hover:bg-craie min-h-touch inline-flex items-center gap-2 border px-3"
                >
                  {{ issue.label }}
                  <span class="tabular font-bold">{{ issue.count }}</span>
                </RouterLink>
              </li>
            </ul>
            <p v-else class="text-ardoise-vive">Rien à vérifier.</p>
          </section>
        </div>
      </div>
    </template>
  </div>
</template>
