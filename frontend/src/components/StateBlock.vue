<script setup lang="ts">
withDefaults(
  defineProps<{
    kind: 'loading' | 'empty' | 'error'
    title: string
    /** Explication, et pour une erreur, ce qu'il faut faire. */
    text?: string
    /** Sans cadre, pour un état posé dans un panneau qui a déjà le sien. */
    flat?: boolean
  }>(),
  { text: undefined, flat: false },
)

defineSlots<{ action?(): unknown }>()

const KIND_CLASSES = {
  loading: 'border-trait bg-surface',
  empty: 'border-trait bg-surface',
  error: 'border-crayon bg-crayon-pale',
} as const
</script>

<template>
  <section
    :role="kind === 'error' ? 'alert' : kind === 'loading' ? 'status' : undefined"
    :aria-busy="kind === 'loading' || undefined"
    :class="flat ? '' : ['rounded-panel border p-4', KIND_CLASSES[kind]]"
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
        <component
          :is="flat ? 'h3' : 'h2'"
          class="text-lg font-bold"
          :class="kind === 'error' ? 'text-crayon' : ''"
        >
          {{ title }}
        </component>
        <p v-if="text" class="mt-1 text-base">{{ text }}</p>
        <div v-if="$slots.action" class="mt-4"><slot name="action" /></div>
      </div>
    </div>
  </section>
</template>
