<script setup lang="ts">
import { computed } from 'vue'
import { ISSUE_LABELS } from '@/constants/labels'

const props = defineProps<{ issues: string[] }>()
// « Statut à clarifier » est déjà dit par l'étape, affichée à côté.
const shown = computed(() => props.issues.filter((code) => code !== 'statut'))
const label = (code: string) => ISSUE_LABELS[code as keyof typeof ISSUE_LABELS] ?? code
</script>

<template>
  <ul v-if="shown.length" class="text-chene flex flex-wrap gap-x-3 text-xs" aria-label="À vérifier">
    <li v-for="code in shown" :key="code">{{ label(code) }}</li>
  </ul>
</template>
