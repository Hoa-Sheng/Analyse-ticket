<script setup lang="ts">
import { computed } from 'vue'
import type { Step } from '@/api/types'
import { JOURNEY_STEPS, STEP_LABELS } from '@/constants/labels'

const props = defineProps<{ step: Step }>()

const MAJOR_GAP = 24 // écart entre deux graduations principales, sur 100 unités
const START = 2
const index = computed(() => JOURNEY_STEPS.indexOf(props.step))
const onJourney = computed(() => index.value >= 0)
const fillWidth = computed(() => Math.max(index.value, 0) * MAJOR_GAP)
const ticks = Array.from({ length: 17 }, (_, k) => ({
  x: START + k * (MAJOR_GAP / 4),
  major: k % 4 === 0,
  rank: k / 4,
}))

// Hors parcours, la ligne est en pointillés : la pastille à côté dit pourquoi.
const OFF_JOURNEY_STROKE: Partial<Record<Step, string>> = {
  info_manquante: 'stroke-chene',
  refuse: 'stroke-crayon',
}

// Le nom de l'étape est déjà écrit à côté (pastille) : la règle le complète pour un lecteur d'écran.
const description = computed(() => {
  if (onJourney.value) {
    return `Étape ${index.value + 1} sur ${JOURNEY_STEPS.length} : ${STEP_LABELS[props.step]}`
  }
  if (props.step === 'refuse') return 'Refusé : le parcours s’arrête ici'
  if (props.step === 'info_manquante') return 'En attente d’une information'
  return 'À clarifier : l’étape n’est pas encore connue'
})
</script>

<template>
  <figure class="@container w-full">
    <svg
      class="block h-5 w-full"
      viewBox="0 0 100 20"
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      <rect :x="START" y="12" width="96" height="3" class="fill-trait" />
      <line
        v-if="!onJourney"
        :x1="START"
        y1="13.5"
        :x2="START + 96"
        y2="13.5"
        stroke-width="3"
        stroke-dasharray="6 4"
        vector-effect="non-scaling-stroke"
        :class="OFF_JOURNEY_STROKE[step] ?? 'stroke-ardoise-claire'"
      />
      <rect v-if="onJourney" :x="START" y="12" :width="fillWidth" height="3" class="fill-ardoise" />
      <line
        v-for="tick in ticks"
        :key="tick.x"
        :x1="tick.x"
        :x2="tick.x"
        :y1="tick.major ? 4 : 8"
        y2="12"
        stroke-width="1"
        vector-effect="non-scaling-stroke"
        :class="onJourney && tick.rank <= index ? 'stroke-ardoise' : 'stroke-ardoise-claire'"
      />
      <!-- Repère de l'étape en cours. -->
      <line
        v-if="onJourney"
        :x1="START + index * MAJOR_GAP"
        :x2="START + index * MAJOR_GAP"
        y1="0"
        y2="16"
        stroke-width="4"
        vector-effect="non-scaling-stroke"
        class="stroke-ardoise"
      />
    </svg>
    <!-- Légende cachée quand elle n'a plus la place, par exemple avec un texte très agrandi. -->
    <div class="relative hidden h-5 text-xs @xs:block" aria-hidden="true">
      <span
        v-for="(journeyStep, i) in JOURNEY_STEPS"
        :key="journeyStep"
        class="absolute whitespace-nowrap"
        :class="[
          i === 0 ? '' : i === JOURNEY_STEPS.length - 1 ? '-translate-x-full' : '-translate-x-1/2',
          i === index ? 'text-ardoise font-bold' : 'text-ardoise-claire',
        ]"
        :style="{ left: `${START + i * MAJOR_GAP}%` }"
        >{{ STEP_LABELS[journeyStep] }}</span
      >
    </div>
    <figcaption class="sr-only">{{ description }}</figcaption>
  </figure>
</template>
