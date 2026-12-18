<script setup lang="ts">
import { ref, useId } from 'vue'

const props = defineProps<{
  /** Ce que la zone attend, lu par les lecteurs d'écran avec le bouton. */
  label: string
  /** Formats acceptés, comme l'attribut `accept` : extensions et types MIME. */
  accept: string[]
  /** Formats en clair, affichés sous la zone. */
  hint: string
  disabled?: boolean
}>()
const emit = defineEmits<{
  /** Fichiers au bon format, et noms des fichiers refusés. */
  files: [accepted: File[], rejected: string[]]
}>()

const input = ref<HTMLInputElement | null>(null)
const over = ref(false)
const hintId = useId()
// Compteur : dragenter et dragleave se déclenchent aussi en passant sur les éléments enfants.
let depth = 0

function isAccepted(file: File): boolean {
  const name = file.name.toLowerCase()
  return props.accept.some((format) =>
    format.startsWith('.') ? name.endsWith(format) : file.type === format,
  )
}

function take(list: FileList | null) {
  const files = Array.from(list ?? [])
  if (props.disabled || files.length === 0) return
  emit(
    'files',
    files.filter(isAccepted),
    files.filter((f) => !isAccepted(f)).map((f) => f.name),
  )
}

function onEnter() {
  depth += 1
  over.value = !props.disabled
}
function onLeave() {
  depth = Math.max(0, depth - 1)
  if (depth === 0) over.value = false
}
function onDrop(event: DragEvent) {
  depth = 0
  over.value = false
  take(event.dataTransfer?.files ?? null)
}
function onPick() {
  take(input.value?.files ?? null)
  if (input.value) input.value.value = '' // le même fichier peut être choisi à nouveau
}
</script>

<template>
  <div
    class="rounded-panel flex min-h-40 flex-col items-center justify-center gap-3 border-2 border-dashed p-6 text-center transition-colors"
    :class="over ? 'border-cordeau bg-cordeau-pale' : 'border-ardoise-claire bg-craie'"
    data-testid="drop-zone"
    @dragenter.prevent="onEnter"
    @dragover.prevent
    @dragleave="onLeave"
    @drop.prevent="onDrop"
  >
    <svg
      class="text-ardoise-claire size-8"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M12 16V4M7 9l5-5 5 5M4 16v4h16v-4" />
    </svg>
    <p class="font-bold">{{ over ? 'Lâche les fichiers ici' : 'Glisse les fichiers ici' }}</p>
    <p class="text-ardoise-claire">ou</p>
    <label
      class="bg-surface text-ardoise border-ardoise-claire hover:bg-craie min-h-touch-lg rounded-control lg:min-h-touch inline-flex cursor-pointer items-center justify-center border px-4 text-base font-bold has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-cordeau"
      :class="{ 'pointer-events-none opacity-60': disabled }"
    >
      Choisir des fichiers
      <input
        ref="input"
        type="file"
        class="sr-only"
        multiple
        :accept="accept.join(',')"
        :disabled="disabled"
        :aria-label="`Choisir des fichiers : ${label}`"
        :aria-describedby="hintId"
        @change="onPick"
      />
    </label>
    <p :id="hintId" class="text-ardoise-claire text-sm">{{ hint }}</p>
  </div>
</template>
