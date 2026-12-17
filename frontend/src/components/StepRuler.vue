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
  <figure class="w-full">
    <svg
      class="h-6 w-full"
      viewBox="0 0 100 24"
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      <rect :x="START" y="14" width="96" height="6" class="fill-trait" />
      <line
        v-if="!onJourney"
        :x1="START"
        y1="17"
        :x2="START + 96"
        y2="17"
        stroke-width="6"
        stroke-dasharray="8 5"
        vector-effect="non-scaling-stroke"
        :class="step === 'info_manquante' ? 'stroke-chene' : 'stroke-ardoise-claire'"
      />
      <rect v-if="onJourney" :x="START" y="14" :width="fillWidth" height="6" class="fill-ardoise" />
      <line
        v-for="tick in ticks"
        :key="tick.x"
        :x1="tick.x"
        :x2="tick.x"
        :y1="tick.major ? 2 : 8"
        y2="14"
        stroke-width="1.5"
        vector-effect="non-scaling-stroke"
        :class="onJourney && tick.rank <= index ? 'stroke-ardoise' : 'stroke-ardoise-claire'"
      />
      <!-- Repère de l'étape en cours. -->
      <line
        v-if="onJourney"
        :x1="START + index * MAJOR_GAP"
        :x2="START + index * MAJOR_GAP"
        y1="0"
        y2="22"
        stroke-width="5"
        vector-effect="non-scaling-stroke"
        class="stroke-ardoise"
      />
      <!-- Arrêt hors parcours : butée au milieu. -->
      <rect
        v-else-if="step === 'info_manquante'"
        x="47"
        y="0"
        width="6"
        height="22"
        class="fill-chene"
      />
      <!-- Refus : butée en bout de règle. -->
      <rect v-else-if="step === 'refuse'" x="93" y="0" width="6" height="22" class="fill-crayon" />
    </svg>
    <div class="relative mt-1 hidden h-6 sm:block" aria-hidden="true">
      <span
        v-for="(code, i) in JOURNEY_STEPS"
        :key="code"
        class="absolute text-xs whitespace-nowrap"
        :class="[
          code === step ? 'text-ardoise font-bold' : 'text-ardoise-claire',
          i === 0 ? 'left-0' : i === JOURNEY_STEPS.length - 1 ? 'right-0' : '-translate-x-1/2',
        ]"
        :style="
          i === 0 || i === JOURNEY_STEPS.length - 1
            ? undefined
            : { left: `${START + i * MAJOR_GAP}%` }
        "
      >
        {{ STEP_LABELS[code] }}
      </span>
    </div>
    <figcaption
      class="mt-1 text-base font-medium"
      :class="[
        step === 'refuse'
          ? 'text-crayon'
          : step === 'info_manquante' || step === 'a_clarifier'
            ? 'text-chene'
            : '',
      ]"
    >
      {{ description }}
    </figcaption>
  </figure>
</template>
