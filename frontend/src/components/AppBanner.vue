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
    class="bg-chene-pale text-ardoise border-chene/25 border-b px-4 py-2 lg:px-8"
  >
    <!-- Espace sur la même ligne : Vue supprime celles qui suivent un retour à la ligne entre deux balises. -->
    <p>
      <strong class="font-bold">{{ text }}.</strong> <span v-if="detail">{{ detail }}.</span>
    </p>
  </div>
</template>
