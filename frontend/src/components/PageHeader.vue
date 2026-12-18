<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
defineSlots<{
  /** Lien de retour, au-dessus du titre. */
  back?(): unknown
  /** Repères courts sous le titre : étape, ville, référence. */
  meta?(): unknown
  /** Boutons de la page, à droite du titre sur ordinateur. */
  actions?(): unknown
}>()
</script>

<template>
  <header class="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
    <div class="flex min-w-0 flex-col gap-1.5">
      <div v-if="$slots.back" class="-mb-1"><slot name="back" /></div>
      <h1 class="text-2xl font-extrabold tracking-tight">{{ title }}</h1>
      <p v-if="subtitle" class="text-ardoise-claire max-w-prose text-lg">{{ subtitle }}</p>
      <div v-if="$slots.meta" class="mt-1 flex flex-wrap items-center gap-x-4 gap-y-2">
        <slot name="meta" />
      </div>
    </div>
    <div v-if="$slots.actions" class="flex shrink-0 flex-wrap gap-2"><slot name="actions" /></div>
  </header>
</template>
