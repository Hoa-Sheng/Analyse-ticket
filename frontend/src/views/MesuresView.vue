<script setup lang="ts">
import BasePanel from '@/components/BasePanel.vue'
import PageHeader from '@/components/PageHeader.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import {
  AUDIT_NOTES,
  AUDIT_ROWS,
  AUDIT_TOTAL,
  KIT_BENCH,
  KIT_BENCH_SUMMARY,
  LIMITS,
  MODEL,
  TIMING,
  TIMING_NOTE,
  TRAP_BENCH,
  TRAP_BENCH_SUMMARY,
  VERDICT_LABELS,
  type Answer,
  type BenchQuestion,
  type Verdict,
} from '@/constants/mesures'

usePageTitle('Mesures')

const VERDICT_CLASSES: Record<Verdict, string> = {
  juste: 'bg-vert-pale text-vert',
  partiel: 'bg-chene-pale text-chene',
  faux: 'bg-crayon-pale text-crayon',
}

const benches = [
  {
    title: 'Les 10 questions du kit',
    intro:
      'Les questions de Bruno demandées par le kit, posées au copilote (graphe) puis au même modèle avec le classeur collé dans le prompt.',
    summary: KIT_BENCH_SUMMARY,
    questions: KIT_BENCH,
  },
  {
    title: 'Questions pièges',
    intro:
      'Des cas où le classeur seul pousse à répondre trop vite : information manquante, remise non vérifiée, référence inconnue, seuil strict.',
    summary: TRAP_BENCH_SUMMARY,
    questions: TRAP_BENCH,
  },
]

const answersOf = (q: BenchQuestion): { mode: string; answer: Answer }[] => [
  { mode: 'Graphe', answer: q.graph },
  { mode: 'Tableur', answer: q.sheet },
]

const percent = (count: number) => Math.round((count / AUDIT_TOTAL) * 100)
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHeader
      title="Mesures"
      subtitle="Ce que le copilote apporte par rapport au tableur, mesuré et rejouable. Chaque réponse a été relue."
    >
      <template #meta>
        <span class="text-ardoise-claire text-xs"
          >Mesures des 17 et 18 décembre 2026 · {{ MODEL }}</span
        >
      </template>
    </PageHeader>

    <BasePanel v-for="bench in benches" :key="bench.title" :title="bench.title">
      <div class="flex flex-col gap-4">
        <p class="max-w-prose">{{ bench.intro }}</p>

        <dl class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div
            v-for="row in bench.summary"
            :key="row.label"
            class="border-trait rounded-control border px-4 py-3"
          >
            <dt class="text-ardoise-claire">{{ row.label }}</dt>
            <dd class="mt-1 flex flex-wrap gap-x-6 gap-y-1">
              <span>
                Graphe : <strong class="tabular text-lg">{{ row.graph }}</strong>
              </span>
              <span>
                Tableur : <strong class="tabular text-lg">{{ row.sheet }}</strong>
              </span>
            </dd>
          </div>
        </dl>

        <ol class="flex flex-col">
          <li
            v-for="q in bench.questions"
            :key="q.id"
            class="border-trait flex flex-col gap-2 border-t py-3 first:border-t-0"
          >
            <p>
              <span class="tabular font-bold">{{ q.id }}.</span> {{ q.question }}
              <span class="text-ardoise-claire block">Attendu : {{ q.expected }}</span>
            </p>
            <div class="grid gap-2 md:grid-cols-2">
              <p
                v-for="{ mode, answer } in answersOf(q)"
                :key="mode"
                class="flex flex-wrap content-start items-baseline gap-x-2"
              >
                <span class="font-bold">{{ mode }}</span>
                <span :class="VERDICT_CLASSES[answer.verdict]" class="badge">{{
                  VERDICT_LABELS[answer.verdict]
                }}</span>
                <span class="min-w-0 basis-full">{{ answer.note }}</span>
              </p>
            </div>
          </li>
        </ol>
      </div>
    </BasePanel>

    <BasePanel title="TVA des anciens devis">
      <div class="flex flex-col gap-4">
        <p class="max-w-prose">
          Les {{ AUDIT_TOTAL }} devis faits à la main (suivi 2026 et 5 PDF), repassés aux règles du
          graphe, sans LLM. Le pré-devis calcule le taux avec ces mêmes règles et pose la question
          quand une information manque.
        </p>
        <ul class="flex flex-col">
          <li
            v-for="row in AUDIT_ROWS"
            :key="row.label"
            class="border-trait flex flex-wrap items-baseline gap-x-4 border-t py-2 first:border-t-0"
          >
            <span class="tabular w-20 shrink-0 text-right">
              <strong class="text-lg">{{ row.count }}</strong>
              <span class="text-ardoise-claire"> · {{ percent(row.count) }} %</span>
            </span>
            <!-- Trop étroit à côté du nombre (texte agrandi) : le libellé passe dessous. -->
            <span class="min-w-0 flex-1 basis-40">{{ row.label }}</span>
          </li>
        </ul>
        <ul class="flex list-disc flex-col gap-1 pl-5">
          <li v-for="note in AUDIT_NOTES" :key="note">{{ note }}</li>
        </ul>
      </div>
    </BasePanel>

    <BasePanel title="Temps du pré-devis">
      <div class="flex flex-col gap-4">
        <p class="max-w-prose">
          Temps que met le programme pour passer des notes de chantier à la fiche chiffrée, sur les
          4 notes du pack. Repère du kit : environ 75 minutes pour un devis fait à la main.
        </p>
        <dl class="grid gap-3 sm:grid-cols-3">
          <div
            v-for="row in TIMING"
            :key="row.label"
            class="border-trait rounded-control border px-4 py-3"
          >
            <dt class="text-ardoise-claire">{{ row.label }}</dt>
            <dd class="tabular mt-1 text-lg font-bold">{{ row.value }}</dd>
          </div>
        </dl>
        <p class="max-w-prose">{{ TIMING_NOTE }}</p>
      </div>
    </BasePanel>

    <BasePanel title="Limites">
      <ul class="flex list-disc flex-col gap-1 pl-5">
        <li v-for="limit in LIMITS" :key="limit">{{ limit }}</li>
      </ul>
    </BasePanel>

    <p class="text-ardoise-claire">
      Méthode, réponses complètes et scripts : <code>docs/mesures.md</code> et
      <code>backend/eval/</code> dans le dépôt.
    </p>
  </div>
</template>
