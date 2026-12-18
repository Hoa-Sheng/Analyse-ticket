<script setup lang="ts">
defineProps<{
  /** Phrase principale, par exemple « Données de démonstration ». */
  text: string
  /** Précision facultative, par exemple « Envoi simulé : aucun email ne part ». */
  detail?: string
}>()
</script>

<template>
  <div
    role="region"
    aria-label="Mode de l’application"
    class="bg-chene-pale text-ardoise px-4 py-1.5 text-xs lg:px-8"
  >
    <p>
      <strong class="font-bold">{{ text }}.</strong>
      <span v-if="detail" class="ml-1">{{ detail }}.</span>
    </p>
  </div>
</template>
