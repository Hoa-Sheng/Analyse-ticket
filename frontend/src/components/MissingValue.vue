<script setup lang="ts">
import { keepPunctuation } from '@/utils/format'

defineProps<{
  /** Pourquoi la valeur est inconnue. */
  reason: string
  /** La question à poser pour la connaître. */
  question?: string | null
  /** Valeur d'origine, telle qu'elle figurait dans le fichier. */
  raw?: string | null
}>()
</script>

<template>
  <div class="border-chene border-l-4 py-1 pl-3 text-base">
    <p class="text-chene font-bold">Inconnu</p>
    <p>{{ reason }}</p>
    <p v-if="question">
      <span class="font-bold">À demander :</span> {{ keepPunctuation(question) }}
    </p>
    <p v-if="raw" class="text-ardoise-claire">
      Valeur d’origine : <code class="tabular break-all">{{ raw }}</code>
    </p>
  </div>
</template>
