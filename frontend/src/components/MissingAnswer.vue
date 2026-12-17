<script setup lang="ts">
import { ref, useId } from 'vue'
import type { Missing } from '@/api/types'
import { keepPunctuation, parseNumber } from '@/utils/format'
import BaseButton from './BaseButton.vue'
import FormField from './FormField.vue'

const props = defineProps<{
  missing: Pick<Missing, 'question' | 'input' | 'choices'> & { reason?: string }
  busy: boolean
  noteOnly?: boolean
  /** Enregistre la réponse et dit si ça a marché. */
  save: (value: string | number | boolean) => Promise<boolean>
}>()

const typed = ref('')
const error = ref<string>()
const noteAdded = ref(false)
const id = useId()

async function submit() {
  const text = typed.value.trim()
  error.value = undefined
  noteAdded.value = false
  if (!text) return
  let value: string | number = text
  if (props.missing.input === 'nombre' && !props.noteOnly) {
    value = parseNumber(text)
    if (Number.isNaN(value)) {
      error.value = 'Écris un nombre, par exemple 25 ou 1548,72.'
      return
    }
  }
  if (!(await props.save(value))) return
  typed.value = ''
  noteAdded.value = Boolean(props.noteOnly)
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <p class="font-bold">{{ keepPunctuation(missing.question) }}</p>
    <p v-if="missing.reason" class="text-ardoise-claire">{{ missing.reason }}</p>
    <div
      v-if="missing.input === 'choix' && !noteOnly"
      class="flex flex-wrap gap-2"
      role="group"
      :aria-label="missing.question"
    >
      <BaseButton
        v-for="choice in missing.choices"
        :key="String(choice.value)"
        class="wrap-anywhere"
        variant="secondary"
        :disabled="busy"
        @click="save(choice.value)"
      >
        {{ choice.label }}
      </BaseButton>
    </div>
    <form v-else class="flex flex-col gap-3 sm:flex-row sm:items-end" @submit.prevent="submit">
      <FormField
        :id="id"
        :label="noteOnly ? 'Ajouter une note' : 'Ta réponse'"
        :error="error"
        required
        class="sm:flex-1"
      >
        <template #default="slot">
          <input
            :id="slot.id"
            v-model="typed"
            class="field-control"
            autocomplete="off"
            :inputmode="missing.input === 'nombre' && !noteOnly ? 'decimal' : undefined"
            :aria-describedby="slot.describedby"
            :aria-invalid="slot.invalid"
          />
        </template>
      </FormField>
      <BaseButton type="submit" :loading="busy" :disabled="!typed.trim()">{{
        noteOnly ? 'Ajouter la note' : 'Enregistrer'
      }}</BaseButton>
    </form>
    <p role="status" class="text-vert font-bold" :class="{ 'sr-only': !noteAdded }">
      {{ noteAdded ? 'Note ajoutée à l’historique.' : '' }}
    </p>
  </div>
</template>
