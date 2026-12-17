<script setup lang="ts">
import { computed, nextTick, useTemplateRef } from 'vue'
import type { PreDevisLine } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import CandidateCard from '@/components/CandidateCard.vue'
import FormField from '@/components/FormField.vue'
import KnownValue from '@/components/KnownValue.vue'
import MissingAnswer from '@/components/MissingAnswer.vue'
import StateBlock from '@/components/StateBlock.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { usePreDevisStore } from '@/stores/preDevis'
import { formatAmount, formatRate } from '@/utils/format'

usePageTitle('Pré-devis')
const s = usePreDevisStore()
const q = computed(() => s.quote)
const result = useTemplateRef('result')

async function prepare() {
  await s.prepare()
  if (s.error || !s.quote) return
  await nextTick()
  result.value?.focus()
  result.value?.scrollIntoView?.({ block: 'start' })
}

const chosen = (line: PreDevisLine) =>
  line.candidates.find((c) => c.product_ref === line.selected_ref)
const ranks = (ids: string[]) =>
  q
    .value!.lines.filter((l) => ids.includes(l.id))
    .map((l) => l.rank)
    .join(', ')
const others = (line: PreDevisLine) =>
  line.candidates.filter((c) => c.product_ref !== line.selected_ref)
</script>

<template>
  <div class="flex flex-col gap-6">
    <header class="flex flex-col gap-2">
      <h1 class="text-2xl font-bold">Pré-devis</h1>
      <p>Colle ou dicte tes notes de chantier. Tu obtiens un brouillon chiffré, à vérifier.</p>
    </header>

    <form class="flex flex-col gap-3" @submit.prevent="prepare">
      <FormField id="notes" label="Notes de chantier" required>
        <template #default="slot">
          <textarea
            :id="slot.id"
            v-model="s.notes"
            class="field-control field-sizing-content min-h-40 py-2"
            maxlength="10000"
            placeholder="Salon : baie 240 alu, dépose ok. 3 volets roulants électriques. Maison de 1978."
          />
        </template>
      </FormField>
      <BaseButton
        type="submit"
        class="sm:self-start"
        :loading="s.busy === 'prepare'"
        :disabled="!s.notes.trim() || Boolean(s.busy)"
      >
        {{ q ? 'Refaire le pré-devis' : 'Préparer le pré-devis' }}
      </BaseButton>
    </form>

    <StateBlock
      v-if="s.busy === 'prepare'"
      kind="loading"
      title="Lecture de tes notes"
      text="Ça peut prendre plus d’une minute."
    >
      <template #action>
        <BaseButton variant="secondary" @click="s.cancel">Annuler</BaseButton>
      </template>
    </StateBlock>
    <StateBlock
      v-if="s.error"
      kind="error"
      title="Ça n’a pas marché"
      :text="`${s.error.message} Ta saisie est gardée.`"
    />

    <div
      v-if="q && s.busy !== 'prepare'"
      ref="result"
      tabindex="-1"
      class="flex flex-col gap-6 outline-none"
    >
      <section
        aria-labelledby="total"
        class="border-cordeau bg-cordeau-pale rounded-control flex flex-col gap-3 border-2 p-4"
      >
        <h2 id="total" class="text-xl font-bold">
          Brouillon pour
          <template v-if="q.client.value">{{ q.client.value }}</template>
          <span v-else class="text-chene">un client inconnu</span>
        </h2>
        <dl v-if="q.totals.complete" class="flex flex-col gap-1">
          <div class="flex flex-wrap justify-between gap-x-4">
            <dt>Total HT</dt>
            <dd class="tabular">{{ formatAmount(q.totals.amount_ht!) }}</dd>
          </div>
          <div
            v-for="rate in q.totals.tva_by_rate"
            :key="rate.rate_pct"
            class="flex flex-wrap justify-between gap-x-4"
          >
            <dt>TVA {{ formatRate(rate.rate_pct) }}</dt>
            <dd class="tabular">{{ formatAmount(rate.amount) }}</dd>
          </div>
          <div class="flex flex-wrap justify-between gap-x-4 text-xl font-bold">
            <dt>Total TTC</dt>
            <dd class="tabular">{{ formatAmount(q.totals.amount_ttc!) }}</dd>
          </div>
        </dl>
        <div v-else>
          <p class="text-chene text-lg font-bold">Total inconnu pour l’instant</p>
          <p>
            Il manque des informations.
            <template v-if="q.totals.products_ht_without_labour !== null">
              Produits seuls : {{ formatAmount(q.totals.products_ht_without_labour) }} HT, sans la
              pose ni la TVA.
            </template>
          </p>
        </div>
        <p>{{ q.warning }}</p>
        <p class="font-bold">
          Ce brouillon n’est pas enregistré : note-le avant de fermer l’appli.
        </p>
      </section>

      <section v-if="q.alerts.length" aria-labelledby="alertes" class="flex flex-col gap-2">
        <h2 id="alertes" class="text-xl font-bold">À vérifier</h2>
        <ul class="flex flex-col gap-2">
          <li
            v-for="alert in q.alerts"
            :key="alert.text"
            class="rounded-control border-l-4 p-3"
            :class="
              alert.level === 'bloquant'
                ? 'border-crayon bg-crayon-pale'
                : 'border-chene bg-chene-pale'
            "
          >
            <span class="font-bold">{{
              alert.level === 'bloquant' ? 'Bloquant : ' : 'Attention : '
            }}</span>
            {{ alert.text }}
          </li>
        </ul>
      </section>

      <section v-if="q.missing.length" aria-labelledby="manque" class="flex flex-col gap-4">
        <h2 id="manque" class="text-xl font-bold">Il manque des informations</h2>
        <div
          v-for="m in q.missing"
          :key="`${m.information}-${m.product_ref}-${m.lines}`"
          class="bg-surface border-chene rounded-control border-l-4 p-4"
        >
          <p class="text-ardoise-claire mb-1">
            Pour {{ m.lines.length > 1 ? 'les lignes' : 'la ligne' }} {{ ranks(m.lines) }}
          </p>
          <MissingAnswer
            :missing="m"
            :busy="Boolean(s.busy)"
            :save="(value) => s.answer(m, value)"
          />
        </div>
      </section>

      <section
        v-for="line in q.lines"
        :key="line.id"
        :aria-labelledby="`ligne-${line.rank}`"
        class="flex flex-col gap-3"
      >
        <h2 :id="`ligne-${line.rank}`" class="text-xl font-bold">
          {{ line.rank }}. {{ line.label }}
        </h2>
        <p v-if="line.quantity.value !== null">
          <template v-if="line.room">{{ line.room }}. </template>Quantité :
          <KnownValue :known="line.quantity" kind="number" />
        </p>
        <MissingAnswer
          v-else-if="line.quantity.missing"
          :missing="{ ...line.quantity.missing, input: 'nombre' }"
          :busy="Boolean(s.busy)"
          :save="(value) => s.setQuantity(line.id, value)"
        />
        <template v-if="chosen(line)">
          <p class="font-bold">
            {{ line.selected_by === 'bruno' ? 'Ton choix' : 'Produit proposé' }}
          </p>
          <CandidateCard :candidate="chosen(line)!" selected :busy="Boolean(s.busy)" />
          <details v-if="others(line).length">
            <summary
              class="text-cordeau min-h-touch flex cursor-pointer items-center font-bold underline"
            >
              Autres produits possibles ({{ others(line).length }})
            </summary>
            <div class="grid grid-cols-1 gap-3 pt-2 lg:grid-cols-2">
              <CandidateCard
                v-for="c in others(line)"
                :key="c.product_ref"
                :candidate="c"
                :selected="false"
                :busy="Boolean(s.busy)"
                @choose="s.choose(line.id, c.product_ref)"
              />
            </div>
          </details>
        </template>
        <p v-else class="text-chene font-bold">
          Aucun produit de ce type au catalogue : à chiffrer par toi.
        </p>
      </section>

      <section
        v-for="list in [
          { id: 'preciser', title: 'À préciser avec le client', items: q.to_clarify },
          { id: 'hors-devis', title: 'Noté, mais pas chiffré', items: q.off_quote },
          { id: 'calculs', title: 'Comment c’est calculé', items: q.notes },
        ].filter((l) => l.items.length)"
        :key="list.id"
        :aria-labelledby="list.id"
      >
        <h2 :id="list.id" class="mb-2 text-xl font-bold">{{ list.title }}</h2>
        <ul class="list-disc pl-5">
          <li v-for="text in list.items" :key="text">{{ text }}</li>
        </ul>
      </section>
    </div>
  </div>
</template>
