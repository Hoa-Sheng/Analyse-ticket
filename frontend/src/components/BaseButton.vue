<script setup lang="ts">
withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'danger'
    type?: 'button' | 'submit' | 'reset'
    loading?: boolean
    disabled?: boolean
  }>(),
  { variant: 'primary', type: 'button', loading: false, disabled: false },
)

const VARIANT_CLASSES = {
  primary: 'bg-cordeau text-surface border-cordeau hover:bg-cordeau-fonce',
  secondary: 'bg-surface text-ardoise border-ardoise-claire hover:bg-craie',
  danger: 'bg-crayon text-surface border-crayon',
} as const
</script>

<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
    class="min-h-touch-lg rounded-control inline-flex items-center justify-center gap-2 border px-4 text-base font-bold lg:min-h-touch disabled:cursor-not-allowed disabled:opacity-60"
    :class="VARIANT_CLASSES[variant]"
  >
    <svg
      v-if="loading"
      class="size-5 animate-spin"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="3"
      aria-hidden="true"
    >
      <path d="M12 3a9 9 0 1 0 9 9" />
    </svg>
    <slot />
  </button>
</template>
