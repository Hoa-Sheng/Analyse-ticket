<script setup lang="ts">
import { computed } from 'vue'
import type { Known } from '@/api/types'
import { formatAmount, formatDate, formatNumber, formatRate } from '@/utils/format'
import MissingValue from './MissingValue.vue'

const props = defineProps<{
  known: Known<number | string | boolean>
  kind: 'amount' | 'rate' | 'date' | 'number' | 'bool'
  /** Affiche la raison et la question quand la valeur manque ; sinon seulement « Inconnu ». */
  full?: boolean
  /** Montant sans la mention HT, quand la colonne ou le libellé la porte déjà. */
  bare?: boolean
}>()

const text = computed(() => {
  const value = props.known.value
  if (value === null) return null
  if (props.kind === 'bool') return value ? 'Oui' : 'Non'
  if (props.kind === 'date') return formatDate(String(value))
  const n = Number(value)
  if (props.kind === 'amount') return props.bare ? formatAmount(n) : `${formatAmount(n)} HT`
  if (props.kind === 'rate') return formatRate(n)
  return formatNumber(n)
})
</script>

<template>
  <span v-if="text !== null" class="tabular">{{ text }}</span>
  <MissingValue
    v-else-if="full"
    :reason="known.missing?.reason ?? 'Cette valeur n’est pas connue.'"
    :question="known.missing?.question"
    :raw="known.raw"
  />
  <span v-else class="text-chene font-bold">Inconnu</span>
</template>
