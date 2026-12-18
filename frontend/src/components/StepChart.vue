<script setup lang="ts">
import { computed } from 'vue'
import type { StepCount } from '@/api/types'
import { STEP_LABELS } from '@/constants/labels'
import { filterToRouteQuery } from '@/utils/ticketFilters'

const props = defineProps<{ steps: StepCount[] }>()
// La plus longue barre prend toute la place ; les autres sont à l'échelle, depuis zéro.
const max = computed(() => Math.max(1, ...props.steps.map((s) => s.count)))
</script>

<template>
  <ul class="@container py-2">
    <li v-for="s in steps" :key="s.step">
      <RouterLink
        :to="{ name: 'tickets', query: filterToRouteQuery(s.filter) }"
        class="hover:bg-craie min-h-touch flex flex-wrap items-center justify-between gap-x-3 px-4 @xs:grid @xs:grid-cols-[8rem_1fr_2rem] lg:min-h-9"
      >
        <span>{{ STEP_LABELS[s.step] }}</span>
        <!-- Sans place, il reste le nom et le nombre : la barre ne fait que les illustrer. -->
        <span
          class="border-ardoise-claire hidden items-center self-stretch border-l @xs:flex"
          aria-hidden="true"
        >
          <span
            class="bg-cordeau h-3 rounded-r-sm"
            :style="{ width: `${(s.count / max) * 100}%` }"
          />
        </span>
        <span class="tabular text-right font-bold"
          >{{ s.count }}<span class="sr-only"> devis</span></span
        >
      </RouterLink>
    </li>
  </ul>
</template>
