<script setup lang="ts">
import { APP_NAME } from '@/constants/labels'
</script>

<!-- Marque de l'atelier, toujours posée sur l'ardoise : deux pièces assemblées à mi-bois, et l'en-tête des devis. -->
<template>
  <p class="flex items-center gap-3">
    <svg class="size-8 shrink-0" viewBox="0 0 32 32" aria-hidden="true">
      <path d="M3 4h9v8h8v8h-8v8H3z" fill="currentColor" />
      <path d="M14 4h15v24H14v-6h8V10h-8z" class="fill-copeau" />
    </svg>
    <span class="flex flex-col">
      <span class="text-lg leading-6 font-bold">{{ APP_NAME }}</span>
      <span class="text-copeau text-xs">menuiserie RGE · Angers</span>
    </span>
  </p>
</template>
