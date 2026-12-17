<script setup lang="ts">
import { computed } from 'vue'
import { ISSUE_LABELS } from '@/constants/labels'

const props = defineProps<{ issues: string[] }>()
// « Statut à clarifier » est déjà dit par l'étape, affichée à côté.
const shown = computed(() => props.issues.filter((code) => code !== 'statut'))
const label = (code: string) => ISSUE_LABELS[code as keyof typeof ISSUE_LABELS] ?? code
</script>

<template>
  <ul v-if="shown.length" class="flex flex-wrap gap-2" aria-label="À vérifier">
    <li
      v-for="code in shown"
      :key="code"
      class="bg-chene-pale text-chene border-chene rounded-badge inline-flex min-h-7 items-center border px-2 font-bold"
    >
      {{ label(code) }}
    </li>
  </ul>
</template>
