<script setup lang="ts">
import { RouterLink, type RouteLocationRaw } from 'vue-router'

defineProps<{
  label: string
  /** Longueur de la barre, de 0 à 1 : la valeur rapportée à la plus grande du graphique. */
  ratio: number
  /** Classe de couleur de la barre, tirée du thème (fill-cordeau, fill-vert…). */
  fill: string
  /** Lien vers la liste filtrée ; sans lien, la ligne est un simple texte. */
  to?: RouteLocationRaw
}>()
// La valeur, écrite en clair : la barre ne fait que l'illustrer.
defineSlots<{ default(): unknown }>()
</script>

<template>
  <component
    :is="to ? RouterLink : 'div'"
    :to="to"
    class="flex flex-col gap-1 px-4 py-1.5"
    :class="{ 'hover:bg-craie': to }"
  >
    <span class="flex flex-wrap items-baseline justify-between gap-x-3">
      <span>{{ label }}</span>
      <span class="tabular font-bold"><slot /></span>
    </span>
    <svg class="h-3 w-full" aria-hidden="true">
      <!-- Le bout gauche, arrondi, sort du cadre : la base reste droite, seul le bout est arrondi. -->
      <rect
        x="-4"
        height="100%"
        rx="4"
        :class="fill"
        :style="{ width: `calc(${ratio * 100}% + 4px)` }"
      />
    </svg>
  </component>
</template>
