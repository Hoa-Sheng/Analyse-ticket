<script setup lang="ts">
import type { Candidate } from '@/api/types'
import { formatAmount, formatRate } from '@/utils/format'
import BaseButton from './BaseButton.vue'
import SourceList from './SourceList.vue'

defineProps<{ candidate: Candidate; selected: boolean; busy: boolean }>()
defineEmits<{ choose: [] }>()
</script>

<template>
  <article
    class="rounded-control flex flex-col gap-3 border p-4"
    :class="
      selected
        ? 'border-cordeau bg-cordeau-pale shadow-[inset_0_0_0_1px_var(--color-cordeau)]'
        : 'border-trait bg-surface'
    "
  >
    <header class="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
      <div class="min-w-0 flex-1 basis-48">
        <p class="font-bold">{{ candidate.label }}</p>
        <p class="text-ardoise-claire wrap-anywhere">
          {{ candidate.supplier }}, {{ candidate.product_ref }}
        </p>
      </div>
      <dl class="grid grid-cols-[auto_auto] gap-x-4 gap-y-0.5">
        <dt class="text-ardoise-claire">Total HT</dt>
        <dd v-if="candidate.pricing.amount_ht !== null" class="tabular text-right font-bold">
          {{ formatAmount(candidate.pricing.amount_ht) }}
        </dd>
        <dd v-else class="text-chene text-right font-bold">Inconnu</dd>
        <dt class="text-ardoise-claire">TVA</dt>
        <dd v-if="candidate.pricing.tva_pct !== null" class="tabular text-right font-bold">
          {{ formatRate(candidate.pricing.tva_pct) }}
        </dd>
        <dd v-else class="text-chene text-right font-bold">Inconnu</dd>
      </dl>
    </header>
    <ul v-if="candidate.pros.length || candidate.cons.length" class="flex flex-col gap-1">
      <li v-for="text in candidate.pros" :key="text">
        <span class="text-vert font-bold">Pour :</span> {{ text }}
      </li>
      <li v-for="text in candidate.cons" :key="text">
        <span class="text-chene font-bold">Attention :</span> {{ text }}
      </li>
    </ul>
    <details>
      <summary class="link min-h-touch flex cursor-pointer items-center">
        Détail du prix, conditions et sources
      </summary>
      <div class="flex flex-col gap-3 pb-2">
        <p>
          Produits : {{ formatAmount(candidate.pricing.products_ht) }} HT. Pose :
          {{
            candidate.pricing.labour_ht === null
              ? 'inconnue'
              : `${formatAmount(candidate.pricing.labour_ht)} HT`
          }}.
        </p>
        <ul class="list-disc pl-5">
          <li v-for="text in candidate.conditions" :key="text">{{ text }}</li>
        </ul>
        <p v-if="candidate.tva.mention">À écrire sur le devis : {{ candidate.tva.mention }}</p>
        <SourceList :sources="candidate.sources" />
      </div>
    </details>
    <BaseButton v-if="!selected" variant="secondary" :disabled="busy" @click="$emit('choose')">
      Choisir ce produit
    </BaseButton>
  </article>
</template>
