<script setup lang="ts">
import type { EmailStatus } from '@/api/types'
import { EMAIL_STATUS_LABELS } from '@/constants/labels'

defineProps<{ status: EmailStatus }>()

const STYLES: Record<EmailStatus, string> = {
  brouillon: 'bg-surface text-ardoise border-ardoise-claire border-dashed',
  valide: 'bg-ardoise-pale text-ardoise border-ardoise',
  envoye: 'bg-vert-pale text-vert border-vert',
  echec: 'bg-crayon-pale text-crayon border-crayon',
  annule: 'bg-surface text-ardoise-claire border-ardoise-claire line-through',
}
</script>

<template>
  <span
    class="rounded-badge inline-flex min-h-6 items-center border px-2 text-xs font-bold whitespace-nowrap"
    :class="STYLES[status]"
  >
    {{ EMAIL_STATUS_LABELS[status] }}
  </span>
</template>
