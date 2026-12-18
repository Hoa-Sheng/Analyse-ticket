<script setup lang="ts">
import type { Source } from '@/api/types'

defineProps<{ sources: Source[] }>()
</script>

<template>
  <div v-if="sources.length" class="text-ardoise-claire text-xs">
    <p class="font-bold">Sources</p>
    <ul class="list-disc pl-5">
      <li v-for="source in sources" :key="source.label">{{ source.label }}</li>
    </ul>
  </div>
  <p v-else class="text-chene text-xs font-bold">Réponse sans source, à vérifier.</p>
</template>
