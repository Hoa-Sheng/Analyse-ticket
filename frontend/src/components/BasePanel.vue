<script setup lang="ts">
import { useId } from 'vue'

defineProps<{
  title: string
  /** Nombre d'éléments, affiché à côté du titre. */
  count?: number
  /** Sans marge intérieure : pour une liste ou un tableau qui va jusqu'au bord. */
  flush?: boolean
  /** Titre réservé aux lecteurs d'écran, quand il répéterait ce qui est déjà écrit juste à côté. */
  titleHidden?: boolean
}>()
defineSlots<{ default(): unknown; actions?(): unknown }>()
const id = useId()
</script>

<template>
  <section :aria-labelledby="id" class="panel">
    <h2 v-if="titleHidden" :id="id" class="sr-only">{{ title }}</h2>
    <div
      v-else
      class="border-trait flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b px-4 py-2.5"
    >
      <div class="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
        <h2 :id="id" class="min-w-0 text-lg font-bold">{{ title }}</h2>
        <span
          v-if="count !== undefined"
          class="tabular bg-ardoise-pale rounded-full px-2 text-xs leading-6 font-bold"
          >{{ count }}</span
        >
      </div>
      <slot name="actions" />
    </div>
    <div :class="{ 'p-4': !flush }"><slot /></div>
  </section>
</template>
