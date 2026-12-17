<script setup lang="ts">
withDefaults(
  defineProps<{
    kind: 'loading' | 'empty' | 'error'
    title: string
    /** Explication, et pour une erreur, ce qu'il faut faire. */
    text?: string
  }>(),
  { text: undefined },
)

defineSlots<{ action?(): unknown }>()

const KIND_CLASSES = {
  loading: 'border-trait bg-surface',
  empty: 'border-ardoise-claire border-dashed bg-surface',
  error: 'border-crayon bg-crayon-pale',
} as const
</script>

<template>
  <section
    :role="kind === 'error' ? 'alert' : kind === 'loading' ? 'status' : undefined"
    :aria-busy="kind === 'loading' || undefined"
    class="rounded-control border-2 p-5"
    :class="KIND_CLASSES[kind]"
  >
    <div class="flex items-start gap-3">
      <svg
        v-if="kind === 'loading'"
        class="mt-0.5 size-6 shrink-0 animate-spin"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="3"
        aria-hidden="true"
      >
        <path d="M12 3a9 9 0 1 0 9 9" />
      </svg>
      <div>
        <h2 class="text-lg font-bold" :class="kind === 'error' ? 'text-crayon' : ''">
          {{ title }}
        </h2>
        <p v-if="text" class="mt-1 text-base">{{ text }}</p>
        <div v-if="$slots.action" class="mt-4"><slot name="action" /></div>
      </div>
    </div>
  </section>
</template>
