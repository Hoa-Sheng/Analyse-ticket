<script setup lang="ts">
import { computed, onMounted, reactive } from 'vue'
import { getDashboard, type Dashboard, type Figure, type TodoItem } from '@/api'
import BasePanel from '@/components/BasePanel.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import KnownValue from '@/components/KnownValue.vue'
import PageHeader from '@/components/PageHeader.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useRequest } from '@/composables/useRequest'
import { usePageTitle } from '@/composables/usePageTitle'
import { formatDate } from '@/utils/format'
import { filterToRouteQuery } from '@/utils/ticketFilters'

const VISIBLE_PER_GROUP = 5

const GROUP_TITLES: Record<TodoItem['kind'], string> = {
  email_a_valider: 'Emails à valider',
  devis_a_faire: 'Devis à faire',
  info_manquante: 'Informations manquantes',
  relance_en_retard: 'Relances en retard',
}

usePageTitle('Accueil')
const dashboard = useRequest<Dashboard>()
const load = () => dashboard.run((signal) => getDashboard(signal))
onMounted(load)

const expanded = reactive(new Set<string>())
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
const issues = computed(() => dashboard.data.value?.data_issues.filter((i) => i.count > 0) ?? [])

const todoLink = (item: TodoItem) =>
  item.email_id === null ? `/tickets/${item.ticket_id}` : `/emails/${item.email_id}`
const figureKind = (figure: Figure) => (figure.unit === 'eur' ? 'amount' : 'number')
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHeader title="Accueil">
      <template #actions>
        <RouterLink
          to="/pre-devis"
          class="bg-cordeau text-surface border-cordeau hover:bg-cordeau-fonce min-h-touch-lg rounded-control lg:min-h-touch inline-flex items-center justify-center border px-4 text-base font-bold"
        >
          Nouveau pré-devis
        </RouterLink>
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

      <div class="grid grid-cols-1 gap-6 xl:grid-cols-3 xl:items-start">
        <BasePanel title="Les chiffres" flush class="order-2 lg:order-1 xl:col-span-3">
          <ul
            v-if="dashboard.data.value.figures.length"
            class="bg-trait rounded-b-panel flex flex-wrap gap-px overflow-hidden"
          >
            <li
              v-for="figure in dashboard.data.value.figures"
              :key="figure.key"
              class="bg-surface grow"
              :class="
                figure.unit === 'eur'
                  ? 'order-first basis-full lg:order-none lg:basis-0 lg:grow-[2]'
                  : 'basis-[calc(50%-1px)] lg:basis-0'
              "
            >
              <RouterLink
                :to="{ name: 'tickets', query: filterToRouteQuery(figure.filter) }"
                class="hover:bg-craie flex h-full flex-col gap-1 p-4"
              >
                <span>{{ figure.label }}</span>
                <span class="tabular text-2xl font-bold">
                  <KnownValue :known="figure.value" :kind="figureKind(figure)" />
                </span>
                <span v-if="figure.note" class="text-ardoise-vive text-base">{{
                  figure.note
                }}</span>
              </RouterLink>
            </li>
          </ul>
          <div v-else class="p-4">
            <StateBlock flat kind="empty" title="Pas de chiffres pour l’instant" />
          </div>
        </BasePanel>

        <BasePanel
          title="À traiter maintenant"
          :count="todo.length"
          flush
          class="order-1 lg:order-2 xl:col-span-2"
        >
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
                class="bg-craie border-trait text-ardoise-vive flex items-baseline justify-between border-b px-4 py-2 font-bold"
              >
                {{ group.title }}
                <span class="tabular">{{ group.items.length }}</span>
              </h3>
              <ul class="divide-trait divide-y">
                <li v-for="item in group.shown" :key="`${item.ticket_id}-${item.email_id}`">
                  <RouterLink
                    :to="todoLink(item)"
                    class="hover:bg-craie min-h-touch-lg flex flex-col gap-1 px-4 py-3 lg:flex-row lg:items-center lg:gap-4"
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
              <div v-if="group.items.length > VISIBLE_PER_GROUP && !expanded.has(group.kind)">
                <button
                  type="button"
                  class="text-cordeau hover:bg-craie border-trait min-h-touch-lg lg:min-h-touch w-full border-t px-4 text-left font-bold"
                  @click="expanded.add(group.kind)"
                >
                  Voir les {{ group.items.length - VISIBLE_PER_GROUP }} autres
                </button>
              </div>
            </section>
          </div>
        </BasePanel>

        <div class="order-3 flex flex-col gap-6">
          <BasePanel title="Les poses à venir" flush>
            <ul
              v-if="dashboard.data.value.upcoming_jobs.items.length"
              class="divide-trait divide-y"
            >
              <li v-for="(job, i) in dashboard.data.value.upcoming_jobs.items" :key="i" class="p-4">
                <p class="font-bold">{{ formatDate(job.day) }}, {{ job.client }}</p>
                <p>{{ job.work }}, {{ job.place }}</p>
                <p class="text-ardoise-vive">
                  {{ job.team }}, semaine {{ job.week
                  }}<template v-if="job.planned_hours !== null"
                    >, {{ job.planned_hours.toLocaleString('fr-FR') }} h prévues</template
                  >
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

          <BasePanel title="Données à vérifier" flush>
            <ul v-if="issues.length" class="divide-trait divide-y">
              <li v-for="issue in issues" :key="issue.kind">
                <RouterLink
                  :to="{ name: 'tickets', query: filterToRouteQuery(issue.filter) }"
                  class="hover:bg-craie min-h-touch-lg flex items-center justify-between gap-3 px-4 py-3"
                >
                  <span>{{ issue.label }}</span>
                  <span class="tabular font-bold">{{ issue.count }}</span>
                </RouterLink>
              </li>
            </ul>
            <div v-else class="p-4">
              <StateBlock flat kind="empty" title="Rien à vérifier" />
            </div>
          </BasePanel>
        </div>
      </div>
    </template>
  </div>
</template>
