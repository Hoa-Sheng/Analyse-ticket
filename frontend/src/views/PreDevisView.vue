<script setup lang="ts">
import { computed, nextTick, useTemplateRef } from 'vue'
import type { PreDevisLine } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import BasePanel from '@/components/BasePanel.vue'
import CandidateCard from '@/components/CandidateCard.vue'
import FormField from '@/components/FormField.vue'
import KnownValue from '@/components/KnownValue.vue'
import MissingAnswer from '@/components/MissingAnswer.vue'
import PageHeader from '@/components/PageHeader.vue'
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
    <PageHeader
      title="Pré-devis"
      subtitle="Colle ou dicte tes notes de chantier. Tu obtiens un brouillon chiffré, à vérifier."
    />

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start">
      <BasePanel title="Tes notes" title-hidden :class="{ 'lg:col-span-2': q }">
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
      </BasePanel>

      <BasePanel v-if="!q" title="Ce que tu obtiens">
        <ul class="flex flex-col gap-3">
          <li>
            <span class="font-bold">Des produits proposés, avec leur source.</span>
            Pour chaque ligne, le produit retenu et les autres produits possibles à comparer.
          </li>
          <li>
            <span class="font-bold">Des questions quand une information manque.</span>
            Âge du logement, local professionnel, étage : tu réponds ici, le calcul se refait.
          </li>
          <li>
            <span class="font-bold">Un total seulement quand tout est connu.</span>
            Sinon il reste marqué inconnu, jamais un prix au hasard.
          </li>
        </ul>
      </BasePanel>
    </div>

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
      class="flex flex-col gap-6 outline-none lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start"
    >
      <!-- Récapitulatif façon devis : libellés à gauche, montants alignés à droite. -->
      <BasePanel
        :title="`Brouillon pour ${q.client.value ?? 'un client inconnu'}`"
        class="lg:sticky lg:top-6 lg:col-start-2 lg:row-start-1"
      >
        <div class="flex flex-col gap-4">
          <dl v-if="q.totals.complete" class="flex flex-col">
            <div class="border-trait flex flex-wrap justify-between gap-x-4 border-b py-2">
              <dt>Total HT</dt>
              <dd class="tabular">{{ formatAmount(q.totals.amount_ht!) }}</dd>
            </div>
            <div
              v-for="rate in q.totals.tva_by_rate"
              :key="rate.rate_pct"
              class="border-trait flex flex-wrap justify-between gap-x-4 border-b py-2"
            >
              <dt>TVA {{ formatRate(rate.rate_pct) }}</dt>
              <dd class="tabular">{{ formatAmount(rate.amount) }}</dd>
            </div>
            <div class="flex flex-wrap justify-between gap-x-4 pt-3 text-xl font-bold">
              <dt>Total TTC</dt>
              <dd class="tabular">{{ formatAmount(q.totals.amount_ttc!) }}</dd>
            </div>
          </dl>
          <div v-else class="border-chene rounded-control border-l-4 pl-3">
            <p class="text-chene text-lg font-bold">Total inconnu pour l’instant</p>
            <p>
              Il manque des informations.
              <template v-if="q.totals.products_ht_without_labour !== null">
                Produits seuls : {{ formatAmount(q.totals.products_ht_without_labour) }} HT, sans la
                pose ni la TVA.
              </template>
            </p>
          </div>
          <p class="text-ardoise-claire">{{ q.warning }}</p>
          <p class="font-bold">
            Ce brouillon n’est pas enregistré : note-le avant de fermer l’appli.
          </p>
        </div>
      </BasePanel>

      <div class="flex flex-col gap-6 lg:col-start-1 lg:row-start-1">
        <BasePanel v-if="q.alerts.length" title="À vérifier" :count="q.alerts.length">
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
        </BasePanel>

        <BasePanel
          v-if="q.missing.length"
          title="Il manque des informations"
          :count="q.missing.length"
        >
          <div class="divide-trait flex flex-col divide-y">
            <div
              v-for="m in q.missing"
              :key="`${m.information}-${m.product_ref}-${m.lines}`"
              class="py-4 first:pt-0 last:pb-0"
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
          </div>
        </BasePanel>

        <BasePanel v-for="line in q.lines" :key="line.id" :title="`${line.rank}. ${line.label}`">
          <div class="flex flex-col gap-4">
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
              <div class="flex flex-col gap-2">
                <p class="text-ardoise-claire font-bold">
                  {{ line.selected_by === 'bruno' ? 'Ton choix' : 'Produit proposé' }}
                </p>
                <CandidateCard :candidate="chosen(line)!" selected :busy="Boolean(s.busy)" />
              </div>
              <details v-if="others(line).length">
                <summary
                  class="text-cordeau min-h-touch flex cursor-pointer items-center font-bold underline"
                >
                  Autres produits possibles ({{ others(line).length }})
                </summary>
                <div
                  class="grid grid-cols-1 gap-3 pt-2"
                  :class="{ 'xl:grid-cols-2': others(line).length > 1 }"
                >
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
          </div>
        </BasePanel>

        <BasePanel
          v-for="list in [
            { id: 'preciser', title: 'À préciser avec le client', items: q.to_clarify },
            { id: 'hors-devis', title: 'Noté, mais pas chiffré', items: q.off_quote },
            { id: 'calculs', title: 'Comment c’est calculé', items: q.notes },
          ].filter((l) => l.items.length)"
          :key="list.id"
          :title="list.title"
        >
          <ul class="list-disc pl-5">
            <li v-for="text in list.items" :key="text">{{ text }}</li>
          </ul>
        </BasePanel>
      </div>
    </div>
  </div>
</template>
