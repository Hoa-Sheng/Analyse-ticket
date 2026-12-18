<script setup lang="ts">
export type ImportStatus = 'attente' | 'en_cours' | 'ok' | 'deja' | 'erreur'

defineProps<{ name: string; status: ImportStatus; message: string }>()

const LABELS: Record<ImportStatus, string> = {
  attente: 'En attente',
  en_cours: 'Lecture…',
  ok: 'Importé',
  deja: 'Déjà importé',
  erreur: 'Échec',
}
const STYLES: Record<ImportStatus, string> = {
  attente: 'bg-ardoise-pale text-ardoise',
  en_cours: 'bg-cordeau-pale text-cordeau-fonce',
  ok: 'bg-vert-pale text-vert',
  deja: 'bg-chene-pale text-chene',
  erreur: 'bg-crayon-pale text-crayon',
}
</script>

<!-- Un fichier déposé dans « Importer » : son nom, son état, puis ce que le serveur en a tiré. -->
<template>
  <li class="flex flex-col gap-1 py-3">
    <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span class="font-bold break-all">{{ name }}</span>
      <span class="badge" :class="STYLES[status]">{{ LABELS[status] }}</span>
    </div>
    <p v-if="message">{{ message }}</p>
    <slot />
  </li>
</template>
