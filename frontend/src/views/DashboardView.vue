<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getDashboard, type Dashboard, type Figure } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import KnownValue from '@/components/KnownValue.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useRequest } from '@/composables/useRequest'
import { usePageTitle } from '@/composables/usePageTitle'
import { formatDate } from '@/utils/format'
import { filterToRouteQuery } from '@/utils/ticketFilters'

const VISIBLE_TODO = 8

usePageTitle('Accueil')
const dashboard = useRequest<Dashboard>()
const load = () => dashboard.run((signal) => getDashboard(signal))
onMounted(load)

const showAll = ref(false)
const todo = computed(() => dashboard.data.value?.todo ?? [])
const shownTodo = computed(() => (showAll.value ? todo.value : todo.value.slice(0, VISIBLE_TODO)))

const todoLink = (item: { ticket_id: number; email_id: number | null }) =>
  item.email_id === null ? `/tickets/${item.ticket_id}` : `/emails/${item.email_id}`
const figureKind = (figure: Figure) => (figure.unit === 'eur' ? 'amount' : 'number')
</script>

<template>
  <div class="flex flex-col gap-8">
    <h1 class="text-2xl font-bold">Accueil</h1>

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

      <div class="grid grid-cols-1 gap-8 xl:grid-cols-2 xl:items-start">
        <section aria-labelledby="a-traiter" class="flex flex-col gap-3">
          <h2 id="a-traiter" class="text-xl font-bold">À traiter maintenant</h2>
          <StateBlock
            v-if="!todo.length"
            kind="empty"
            title="Rien à traiter"
            text="Tous les devis avancent. Reviens plus tard."
          />
          <ul v-else class="bg-surface border-trait rounded-control divide-trait divide-y border">
            <li v-for="item in shownTodo" :key="`${item.kind}-${item.ticket_id}-${item.email_id}`">
              <RouterLink
                :to="todoLink(item)"
                class="min-h-touch-lg flex items-center justify-between gap-3 p-4"
              >
                <span class="flex flex-col">
                  <span class="font-bold">{{ item.title }}</span>
                  <span>{{ item.detail }}</span>
                  <span class="text-cordeau mt-1 font-bold">{{ item.action_label }}</span>
                </span>
                <svg
                  class="size-6 shrink-0"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  aria-hidden="true"
                >
                  <path d="M9 5l7 7-7 7" />
                </svg>
              </RouterLink>
            </li>
          </ul>
          <BaseButton
            v-if="todo.length > VISIBLE_TODO && !showAll"
            variant="secondary"
            @click="showAll = true"
          >
            Voir les {{ todo.length - VISIBLE_TODO }} autres
          </BaseButton>
        </section>

        <div class="flex flex-col gap-8">
          <section aria-labelledby="chiffres" class="flex flex-col gap-3">
            <h2 id="chiffres" class="text-xl font-bold">Les chiffres</h2>
            <ul v-if="dashboard.data.value.figures.length" class="flex flex-wrap gap-2">
              <li
                v-for="figure in dashboard.data.value.figures"
                :key="figure.key"
                class="grow"
                :class="figure.unit === 'eur' ? 'basis-full' : 'basis-24'"
              >
                <RouterLink
                  :to="{ name: 'tickets', query: filterToRouteQuery(figure.filter) }"
                  class="bg-surface border-trait rounded-control min-h-touch-lg flex h-full flex-col justify-between border p-3"
                >
                  <span>{{ figure.label }}</span>
                  <span class="text-xl font-bold">
                    <KnownValue :known="figure.value" :kind="figureKind(figure)" />
                  </span>
                  <span v-if="figure.note" class="text-ardoise-claire">{{ figure.note }}</span>
                </RouterLink>
              </li>
            </ul>
            <StateBlock v-else kind="empty" title="Pas de chiffres pour l’instant" />
          </section>

          <section aria-labelledby="poses" class="flex flex-col gap-3">
            <h2 id="poses" class="text-xl font-bold">Les poses à venir</h2>
            <ul
              v-if="dashboard.data.value.upcoming_jobs.items.length"
              class="bg-surface border-trait rounded-control divide-trait divide-y border"
            >
              <li v-for="(job, i) in dashboard.data.value.upcoming_jobs.items" :key="i" class="p-4">
                <p class="font-bold">{{ formatDate(job.day) }} · {{ job.client }}</p>
                <p>{{ job.work }}, {{ job.place }}</p>
                <p class="text-ardoise-claire">
                  {{ job.team }}, semaine {{ job.week
                  }}<template v-if="job.planned_hours !== null">
                    · {{ job.planned_hours.toLocaleString('fr-FR') }} h prévues</template
                  >
                </p>
              </li>
            </ul>
            <StateBlock
              v-else
              kind="empty"
              title="Aucune pose à venir"
              :text="dashboard.data.value.upcoming_jobs.empty_reason ?? undefined"
            />
          </section>

          <section aria-labelledby="verifier" class="flex flex-col gap-3">
            <h2 id="verifier" class="text-xl font-bold">Données à vérifier</h2>
            <ul
              v-if="dashboard.data.value.data_issues.length"
              class="bg-surface border-trait rounded-control divide-trait divide-y border"
            >
              <li v-for="issue in dashboard.data.value.data_issues" :key="issue.kind">
                <RouterLink
                  :to="{ name: 'tickets', query: filterToRouteQuery(issue.filter) }"
                  class="min-h-touch-lg flex items-center justify-between gap-3 p-4"
                >
                  <span>{{ issue.label }}</span>
                  <span class="tabular font-bold">{{ issue.count }}</span>
                </RouterLink>
              </li>
            </ul>
            <StateBlock v-else kind="empty" title="Rien à vérifier" />
          </section>
        </div>
      </div>
    </template>
  </div>
</template>
