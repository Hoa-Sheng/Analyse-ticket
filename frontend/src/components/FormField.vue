<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  /** Identifiant du champ ; relie le libellé et l'erreur. */
  id: string
  label: string
  error?: string
  required?: boolean
}>()

defineSlots<{
  default(props: { id: string; describedby: string | undefined; invalid: boolean }): unknown
}>()

const errorId = computed(() => `${props.id}-erreur`)
const describedby = computed(() => (props.error ? errorId.value : undefined))
</script>

<template>
  <div class="flex flex-col gap-1.5">
    <label :for="id" class="text-base font-bold">
      {{ label }}
      <span v-if="!required" class="text-ardoise-claire font-normal">(facultatif)</span>
    </label>
    <slot :id="id" :describedby="describedby" :invalid="Boolean(error)" />
    <p v-if="error" :id="errorId" class="text-crayon text-base font-bold">{{ error }}</p>
  </div>
</template>
