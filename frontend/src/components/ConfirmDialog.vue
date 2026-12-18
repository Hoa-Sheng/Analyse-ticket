<script setup lang="ts">
import { ref, useId, watch } from 'vue'
import BaseButton from './BaseButton.vue'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title: string
    text?: string
    confirmLabel: string
    cancelLabel?: string
    /** Action irréversible : bouton rouge, focus sur « Annuler ». */
    danger?: boolean
    loading?: boolean
  }>(),
  { text: undefined, cancelLabel: 'Annuler', danger: false, loading: false },
)
const emit = defineEmits<{ 'update:modelValue': [value: boolean]; confirm: [] }>()

const titleId = useId()
const dialog = ref<HTMLDialogElement | null>(null)

watch(
  () => props.modelValue,
  (open) => {
    const el = dialog.value
    if (!el) return
    if (open && !el.open) el.showModal()
    else if (!open && el.open) el.close()
  },
  { flush: 'post' },
)
</script>

<template>
  <!-- Le focus revient seul au bouton d'origine à la fermeture (comportement natif). -->
  <dialog
    ref="dialog"
    :aria-labelledby="titleId"
    class="bg-surface text-ardoise border-ardoise mt-auto mb-0 w-full max-w-none border-t-4 p-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] backdrop:bg-ardoise/60 backdrop:backdrop-blur-[2px] sm:m-auto sm:max-w-md sm:rounded-panel sm:border sm:pb-5 sm:shadow-xl"
    @close="emit('update:modelValue', false)"
  >
    <h2 :id="titleId" class="text-xl font-bold">{{ title }}</h2>
    <p v-if="text" class="mt-2">{{ text }}</p>
    <div class="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-end">
      <BaseButton
        variant="secondary"
        :disabled="loading"
        :autofocus="danger"
        @click="emit('update:modelValue', false)"
      >
        {{ cancelLabel }}
      </BaseButton>
      <BaseButton
        :variant="danger ? 'danger' : 'primary'"
        :loading="loading"
        @click="emit('confirm')"
      >
        {{ confirmLabel }}
      </BaseButton>
    </div>
  </dialog>
</template>
