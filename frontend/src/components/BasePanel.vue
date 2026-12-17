<script setup lang="ts">
import { useId } from 'vue'

defineProps<{
  title: string
  /** Nombre d'éléments, affiché à côté du titre. */
  count?: number
  /** Sans marge intérieure : pour une liste ou un tableau qui va jusqu'au bord. */
  flush?: boolean
}>()
defineSlots<{ default(): unknown; actions?(): unknown }>()
const id = useId()
</script>

<template>
  <section :aria-labelledby="id" class="bg-surface border-trait rounded-panel border">
    <div
      class="border-trait flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b px-4 py-2"
    >
      <h2 :id="id" class="text-lg font-bold">{{ title }}</h2>
      <span v-if="count !== undefined" class="tabular text-ardoise-claire">{{ count }}</span>
      <slot name="actions" />
    </div>
    <div :class="{ 'p-4': !flush }"><slot /></div>
  </section>
</template>
