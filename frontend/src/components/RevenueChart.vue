<script setup lang="ts">
import { computed } from 'vue'
import type { MonthRevenue } from '@/api/types'
import BarRow from '@/components/BarRow.vue'
import StateBlock from '@/components/StateBlock.vue'
import { formatAmount } from '@/utils/format'

const props = defineProps<{ months: MonthRevenue[]; note: string | null }>()
// Une seule échelle pour les deux séries et tous les mois : les barres se comparent entre elles.
const max = computed(() => Math.max(1, ...props.months.flatMap((m) => [m.signed, m.awaiting])))
const monthName = new Intl.DateTimeFormat('fr-FR', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})
const formatMonth = (month: string) => monthName.format(new Date(`${month}-01T00:00:00Z`))
</script>

<template>
  <div class="pb-2">
    <p class="text-ardoise-claire px-4 pt-3">Montants HT, par mois de la date du devis.</p>
    <div v-if="!months.length" class="px-4 pt-2">
      <StateBlock
        flat
        kind="empty"
        title="Rien à afficher"
        text="Aucun devis signé ou envoyé n’a une date et un montant connus."
      />
    </div>
    <section v-for="m in months" :key="m.month" :aria-label="formatMonth(m.month)">
      <h3 class="px-4 pt-3 font-bold first-letter:uppercase">{{ formatMonth(m.month) }}</h3>
      <BarRow label="Signés" :ratio="m.signed / max" fill="fill-vert">{{
        formatAmount(m.signed)
      }}</BarRow>
      <BarRow label="En attente de réponse" :ratio="m.awaiting / max" fill="fill-cordeau">{{
        formatAmount(m.awaiting)
      }}</BarRow>
    </section>
    <p v-if="note" class="text-ardoise-claire px-4 pt-2">{{ note }}</p>
  </div>
</template>
