<script setup lang="ts">
import { computed } from 'vue'
import type { Step } from '@/api/types'
import { STEP_LABELS } from '@/constants/labels'

const props = defineProps<{ step: Step }>()

const STYLES: Record<Step, string> = {
  a_clarifier: 'bg-chene-pale text-chene border-chene border-dashed',
  a_faire: 'bg-surface text-ardoise border-ardoise-claire',
  en_cours: 'bg-ardoise text-surface border-ardoise',
  info_manquante: 'bg-chene-pale text-chene border-chene',
  a_valider: 'bg-ardoise-pale text-ardoise border-ardoise',
  envoye: 'bg-cordeau-pale text-cordeau-fonce border-cordeau',
  accepte: 'bg-vert-pale text-vert border-vert',
  refuse: 'bg-crayon-pale text-crayon border-crayon',
}

// Petits signes pour les étapes qui ne sont pas un simple point du parcours.
const ICONS: Partial<Record<Step, string>> = {
  accepte: 'M4 12l5 5L20 6',
  refuse: 'M6 6l12 12M18 6L6 18',
  info_manquante: 'M12 5v9M12 18v1',
  a_clarifier: 'M9 9a3 3 0 1 1 4 2.8c-.7.4-1 1-1 1.7M12 18v1',
}
const icon = computed(() => ICONS[props.step])
</script>

<template>
  <span
    class="rounded-badge inline-flex min-h-6 items-center gap-1 border px-2 text-xs font-bold whitespace-nowrap"
    :class="STYLES[step]"
  >
    <svg
      v-if="icon"
      class="size-3.5"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="3"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path :d="icon" />
    </svg>
    {{ STEP_LABELS[step] }}
  </span>
</template>
