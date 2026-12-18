<script setup lang="ts">
import { computed } from 'vue'
import type { Step, StepCount } from '@/api/types'
import BarRow from '@/components/BarRow.vue'
import { JOURNEY_STEPS, STEP_LABELS } from '@/constants/labels'
import { filterToRouteQuery } from '@/utils/ticketFilters'

const props = defineProps<{ steps: StepCount[] }>()
// La plus longue barre prend toute la place ; les autres sont à l'échelle, depuis zéro.
const max = computed(() => Math.max(1, ...props.steps.map((s) => s.count)))
const groups = computed(() => [
  { title: 'Le parcours', steps: props.steps.filter((s) => JOURNEY_STEPS.includes(s.step)) },
  { title: 'Hors parcours', steps: props.steps.filter((s) => !JOURNEY_STEPS.includes(s.step)) },
])
// Même couleur que dans le chiffre d'affaires : vert pour signé, bleu pour le parcours, gris à part.
const fill = (step: Step) =>
  step === 'accepte'
    ? 'fill-vert'
    : JOURNEY_STEPS.includes(step)
      ? 'fill-cordeau'
      : 'fill-ardoise-claire'
</script>

<template>
  <div class="pb-2">
    <section v-for="group in groups" :key="group.title" :aria-label="group.title">
      <h3 class="text-ardoise-vive px-4 pt-3 font-bold">{{ group.title }}</h3>
      <ul>
        <li v-for="s in group.steps" :key="s.step">
          <BarRow
            :label="STEP_LABELS[s.step]"
            :ratio="s.count / max"
            :fill="fill(s.step)"
            :to="{ name: 'tickets', query: filterToRouteQuery(s.filter) }"
            >{{ s.count }}<span class="sr-only"> devis</span></BarRow
          >
        </li>
      </ul>
    </section>
  </div>
</template>
