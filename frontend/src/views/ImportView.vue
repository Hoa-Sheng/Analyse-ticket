<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import {
  ApiError,
  getInvoices,
  importInvoice,
  importNote,
  type NoteImported,
  type SupplierInvoice,
} from '@/api'
import BasePanel from '@/components/BasePanel.vue'
import DropZone from '@/components/DropZone.vue'
import ErrorBlock from '@/components/ErrorBlock.vue'
import PageHeader from '@/components/PageHeader.vue'
import { usePageTitle } from '@/composables/usePageTitle'
import { formatAmount, formatDate, formatRate } from '@/utils/format'

usePageTitle('Importer')

// Mêmes limites que le serveur (docs/api_contrat.md §8).
const NOTE_MAX_CHARS = 10_000
const IMAGE_MAX_BYTES = 8 * 1024 * 1024
const NOTE_FORMATS = ['.txt', '.md', 'text/plain']
const INVOICE_FORMATS = ['.jpg', '.jpeg', '.png', 'image/jpeg', 'image/png']

type Status = 'attente' | 'en_cours' | 'ok' | 'deja' | 'erreur'
interface Result {
  key: number
  name: string
  status: Status
  message: string
  note?: NoteImported
  invoice?: SupplierInvoice
}

const STATUS_LABELS: Record<Status, string> = {
  attente: 'En attente',
  en_cours: 'Lecture…',
  ok: 'Importé',
  deja: 'Déjà importé',
  erreur: 'Échec',
}
const STATUS_CLASSES: Record<Status, string> = {
  attente: 'bg-ardoise-pale text-ardoise',
  en_cours: 'bg-cordeau-pale text-cordeau',
  ok: 'bg-vert-pale text-vert',
  deja: 'bg-chene-pale text-chene',
  erreur: 'bg-crayon-pale text-crayon',
}

let nextKey = 0
const notes = reactive<Result[]>([])
const invoices = reactive<Result[]>([])
const busy = reactive({ notes: false, invoices: false })

const imported = ref<SupplierInvoice[]>([])
const listError = ref<string | null>(null)

async function loadInvoices() {
  listError.value = null
  try {
    imported.value = await getInvoices()
  } catch (error) {
    listError.value =
      error instanceof ApiError ? error.message : 'Impossible de charger les factures.'
  }
}
onMounted(loadInvoices)

function add(list: Result[], files: File[], rejected: string[], formats: string) {
  const added = files.map((file) => {
    const result = reactive<Result>({
      key: nextKey++,
      name: file.name,
      status: 'attente',
      message: '',
    })
    list.unshift(result)
    return { file, result }
  })
  for (const name of rejected) {
    list.unshift({
      key: nextKey++,
      name,
      status: 'erreur',
      message: `Format non accepté : ${formats} seulement.`,
    })
  }
  return added
}

function fail(result: Result, error: unknown) {
  if (error instanceof ApiError && error.status === 409) {
    result.status = 'deja'
    result.message = error.message
    return
  }
  result.status = 'erreur'
  result.message = error instanceof ApiError ? error.message : 'Le fichier n’a pas pu être lu.'
}

/** Un fichier à la fois : chaque note coûte une requête au LLM, dont le quota est limité. */
async function run(
  key: 'notes' | 'invoices',
  jobs: { file: File; result: Result }[],
  handle: (file: File, result: Result) => Promise<void>,
) {
  if (busy[key]) return
  busy[key] = true
  try {
    for (const { file, result } of jobs) {
      result.status = 'en_cours'
      try {
        await handle(file, result)
      } catch (error) {
        fail(result, error)
      }
    }
  } finally {
    busy[key] = false
  }
}

async function onNotes(files: File[], rejected: string[]) {
  const jobs = add(notes, files, rejected, '.txt ou .md')
  await run('notes', jobs, async (file, result) => {
    const text = await file.text()
    if (!text.trim()) throw new ApiError(422, 'note_vide', 'Le fichier ne contient aucun texte.')
    if (text.length > NOTE_MAX_CHARS) {
      throw new ApiError(422, 'trop_long', 'La note dépasse 10 000 caractères.')
    }
    const note = await importNote(file.name, text)
    Object.assign(result, { status: 'ok', note, message: '' })
  })
}

async function toBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  }
  return btoa(binary)
}

async function onInvoices(files: File[], rejected: string[]) {
  const jobs = add(invoices, files, rejected, 'JPEG ou PNG')
  await run('invoices', jobs, async (file, result) => {
    if (file.size > IMAGE_MAX_BYTES) {
      throw new ApiError(422, 'trop_gros', 'L’image dépasse 8 Mo.')
    }
    const invoice = await importInvoice(file.name, await toBase64(file))
    Object.assign(result, { status: 'ok', invoice, message: '' })
    await loadInvoices()
  })
}

const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? 's' : ''}`
const money = (value: number | null) => (value === null ? 'illisible' : formatAmount(value))
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHeader
      title="Importer"
      subtitle="Dépose les notes de chantier pour créer des devis, et les factures fournisseurs scannées pour les enregistrer. Rien n’est envoyé à un client."
    />

    <div class="grid gap-6 lg:grid-cols-2">
      <BasePanel title="Notes de chantier">
        <div class="flex flex-col gap-4 p-4">
          <p class="max-w-prose">
            Chaque note devient un nouveau devis, avec les ouvrages lus et les questions qu’elle
            laisse ouvertes. La note est gardée avec le devis.
          </p>
          <DropZone
            label="notes de chantier"
            :accept="NOTE_FORMATS"
            hint="Fichiers texte (.txt, .md), 10 000 caractères au plus. Une note à la fois est lue par le LLM."
            @files="onNotes"
          />
          <ul v-if="notes.length" class="divide-trait flex flex-col divide-y" aria-live="polite">
            <li v-for="item in notes" :key="item.key" class="flex flex-col gap-1 py-3">
              <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span class="font-bold break-all">{{ item.name }}</span>
                <span
                  class="rounded-control px-2 text-sm font-bold"
                  :class="STATUS_CLASSES[item.status]"
                  >{{ STATUS_LABELS[item.status] }}</span
                >
              </div>
              <p v-if="item.message">{{ item.message }}</p>
              <template v-if="item.note">
                <p>
                  <RouterLink
                    :to="`/tickets/${item.note.ticket_id}`"
                    class="text-cordeau font-bold underline"
                    >Devis {{ item.note.reference }}</RouterLink
                  >
                  · {{ item.note.client ?? 'Client à préciser' }} · {{ item.note.subject }}
                </p>
                <p class="text-ardoise-claire">
                  {{ plural(item.note.lines, 'ouvrage') }}, {{ item.note.lines_priced }} chiffré{{
                    item.note.lines_priced > 1 ? 's' : ''
                  }}, {{ plural(item.note.questions, 'question') }} à poser.
                </p>
              </template>
            </li>
          </ul>
        </div>
      </BasePanel>

      <BasePanel title="Factures fournisseurs">
        <div class="flex flex-col gap-4 p-4">
          <p class="max-w-prose">
            Chaque scan est lu par OCR, sans LLM. Les montants sont gardés tels qu’ils sont lus ;
            les lectures douteuses sont signalées à vérifier.
          </p>
          <DropZone
            label="factures fournisseurs scannées"
            :accept="INVOICE_FORMATS"
            hint="Images JPEG ou PNG, 8 Mo au plus."
            @files="onInvoices"
          />
          <ul v-if="invoices.length" class="divide-trait flex flex-col divide-y" aria-live="polite">
            <li v-for="item in invoices" :key="item.key" class="flex flex-col gap-1 py-3">
              <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span class="font-bold break-all">{{ item.name }}</span>
                <span
                  class="rounded-control px-2 text-sm font-bold"
                  :class="STATUS_CLASSES[item.status]"
                  >{{ STATUS_LABELS[item.status] }}</span
                >
              </div>
              <p v-if="item.message">{{ item.message }}</p>
              <p v-if="item.invoice">
                {{ item.invoice.supplier ?? 'Fournisseur illisible' }} · n°
                {{ item.invoice.number ?? '?' }} · {{ money(item.invoice.total_ht) }} HT
                <span v-if="item.invoice.to_check.length" class="text-chene font-bold">
                  · {{ plural(item.invoice.to_check.length, 'lecture') }} à vérifier</span
                >
              </p>
            </li>
          </ul>
        </div>
      </BasePanel>
    </div>

    <BasePanel title="Factures fournisseurs enregistrées" :count="imported.length" flush>
      <ErrorBlock v-if="listError" class="m-4" :message="listError" @retry="loadInvoices" />
      <p v-else-if="imported.length === 0" class="text-ardoise-claire p-4">
        Aucune facture pour l’instant.
      </p>
      <ul v-else class="divide-trait divide-y">
        <li v-for="invoice in imported" :key="invoice.id">
          <details class="group">
            <summary
              class="hover:bg-craie flex min-h-touch cursor-pointer flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3"
            >
              <span class="font-bold">{{ invoice.supplier ?? 'Fournisseur illisible' }}</span>
              <span>n° {{ invoice.number ?? '?' }}</span>
              <span>{{
                invoice.invoice_date ? formatDate(invoice.invoice_date) : 'date illisible'
              }}</span>
              <span class="tabular">{{ money(invoice.total_ht) }} HT</span>
              <span
                v-if="invoice.to_check.length"
                class="bg-chene-pale text-chene rounded-control px-2 text-sm font-bold"
                >{{ plural(invoice.to_check.length, 'lecture') }} à vérifier</span
              >
              <span
                v-if="invoice.mention"
                class="bg-ardoise-pale rounded-control px-2 text-sm font-bold"
                >{{ invoice.mention }}</span
              >
            </summary>
            <div class="flex flex-col gap-3 px-4 pb-4">
              <p class="text-ardoise-claire text-sm">Fichier : {{ invoice.filename }}</p>
              <div class="overflow-x-auto">
                <table class="w-full text-left">
                  <thead class="text-ardoise-claire text-sm">
                    <tr>
                      <th scope="col" class="py-1 pr-4">Réf.</th>
                      <th scope="col" class="py-1 pr-4">Désignation</th>
                      <th scope="col" class="py-1 pr-4 text-right">Qté</th>
                      <th scope="col" class="py-1 text-right">PU HT</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="line in invoice.lines"
                      :key="line.rank"
                      class="border-trait border-t"
                    >
                      <td class="py-1 pr-4">{{ line.product_ref ?? '?' }}</td>
                      <td class="py-1 pr-4">{{ line.label }}</td>
                      <td class="tabular py-1 pr-4 text-right">
                        {{ line.quantity ?? `illisible (${line.quantity_raw})` }}
                        <span v-if="line.quantity_computed" class="text-chene text-sm">
                          (déduite du total)</span
                        >
                      </td>
                      <td class="tabular py-1 text-right">{{ money(line.unit_price_ht) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p class="tabular">
                Total HT {{ money(invoice.total_ht) }} · TVA
                {{ invoice.tva_pct === null ? '?' : formatRate(invoice.tva_pct) }}
                {{ money(invoice.tva_amount) }} · TTC {{ money(invoice.total_ttc) }}
              </p>
              <ul v-if="invoice.to_check.length" class="text-chene list-disc pl-5">
                <li v-for="point in invoice.to_check" :key="point">{{ point }}</li>
              </ul>
            </div>
          </details>
        </li>
      </ul>
    </BasePanel>
  </div>
</template>
