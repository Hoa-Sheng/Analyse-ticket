<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { logout } from '@/api'
import AppBanner from '@/components/AppBanner.vue'
import BrandMark from '@/components/BrandMark.vue'
import { bannerFor, useMetaStore } from '@/stores/meta'

const metaStore = useMetaStore()
const banner = computed(() => bannerFor(metaStore.meta))

const NAV_ITEMS = [
  { to: '/', label: 'Accueil', icon: 'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10' },
  { to: '/tickets', label: 'Tickets', icon: 'M4 6h16M4 12h16M4 18h10' },
  { to: '/emails', label: 'Emails', icon: 'M3 6h18v12H3zM3 7l9 7 9-7' },
  { to: '/pre-devis', label: 'Pré-devis', icon: 'M6 3h9l4 4v14H6zM9 12h7M9 16h7' },
  { to: '/assistant', label: 'Assistant', icon: 'M4 4h16v12H11l-5 4v-4H4z' },
  // Sur téléphone, la barre du bas garde 5 liens : l'import se trouve depuis l'accueil.
  {
    to: '/importer',
    label: 'Importer',
    icon: 'M12 15V3M7 8l5-5 5 5M4 15v6h16v-6',
    desktopOnly: true,
  },
  // Page pour la démonstration : sur ordinateur seulement, la barre du bas mobile garde 5 liens.
  {
    to: '/mesures',
    label: 'Mesures',
    icon: 'M4 20V10M10 20V4M16 20v-7M2 20h20',
    desktopOnly: true,
  },
]

const main = ref<HTMLElement | null>(null)
const route = useRoute()
const router = useRouter()

// Rubrique en cours, fiches comprises : le routeur n'allume « Tickets » sur /tickets/7 que pour des routes imbriquées.
const isCurrent = (to: string) =>
  to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(`${to}/`)

async function signOut() {
  await logout()
  await router.replace({ name: 'login' })
}

// Le bandeau « démonstration » ne doit pas manquer : tant qu'il n'est pas chargé, chaque page réessaie.
watch(
  () => route.path,
  () => {
    if (!metaStore.meta) void metaStore.load()
  },
  { immediate: true },
)

// Au changement de page (pas de filtre), le focus revient au contenu.
watch(
  () => route.path,
  async () => {
    await nextTick()
    main.value?.focus({ preventScroll: true })
  },
)
</script>

<template>
  <a
    href="#contenu"
    class="bg-surface text-ardoise border-ardoise sr-only z-50 border-2 px-4 py-3 font-bold focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
    @click.prevent="main?.focus()"
  >
    Aller au contenu
  </a>

  <!-- Ordinateur : l'ardoise à gauche sur toute la hauteur, la page à droite. Téléphone : barre en haut, navigation en bas. -->
  <div
    class="min-h-dvh"
    :class="{
      'lg:grid lg:grid-cols-[var(--spacing-sidebar)_minmax(0,1fr)] lg:grid-rows-[auto_1fr]':
        !route.meta.bare,
    }"
  >
    <header
      v-if="!route.meta.bare"
      class="bg-ardoise text-surface [--focus-color:var(--color-surface)] lg:row-span-2"
    >
      <div
        class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-4 py-2 lg:sticky lg:top-0 lg:h-dvh lg:flex-col lg:flex-nowrap lg:items-stretch lg:overflow-y-auto lg:p-0"
      >
        <BrandMark class="lg:px-5 lg:pt-6 lg:pb-8" />

        <nav
          aria-label="Navigation principale"
          class="bg-ardoise fixed inset-x-0 bottom-0 z-20 pb-[env(safe-area-inset-bottom)] shadow-[0_-1px_3px_rgb(0_0_0/0.15)] lg:static lg:flex-1 lg:pb-0 lg:shadow-none"
        >
          <ul class="grid grid-cols-5 lg:flex lg:flex-col lg:gap-1 lg:pr-3">
            <li
              v-for="item in NAV_ITEMS"
              :key="item.to"
              :class="{ 'hidden lg:block': 'desktopOnly' in item && item.desktopOnly }"
            >
              <RouterLink
                :to="item.to"
                :class="{ 'is-current': isCurrent(item.to) }"
                class="min-h-nav text-ardoise-pale hover:bg-ardoise-vive [&.is-current]:bg-ardoise-vive [&.is-current]:text-surface flex flex-col items-center justify-center gap-1 text-[min(0.875rem,4vw)] transition-colors duration-150 hover:text-surface [&.is-current]:font-bold [&.is-current]:shadow-[inset_0_4px_0_var(--color-copeau)] lg:min-h-touch lg:rounded-r-control lg:flex-row lg:justify-start lg:gap-3 lg:pr-3 lg:pl-5 lg:text-base lg:[&.is-current]:shadow-[inset_4px_0_0_var(--color-copeau)]"
              >
                <svg
                  class="size-6 shrink-0 lg:size-5"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path :d="item.icon" />
                </svg>
                {{ item.label }}
              </RouterLink>
            </li>
          </ul>
        </nav>

        <button
          type="button"
          class="min-h-touch rounded-control text-ardoise-pale hover:bg-ardoise-vive ml-auto inline-flex items-center gap-2 px-3 font-bold transition-colors duration-150 hover:text-surface lg:mx-3 lg:mt-4 lg:mb-5 lg:gap-3 lg:px-4"
          @click="signOut"
        >
          <svg
            class="hidden size-5 shrink-0 lg:block"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M9 4H5v16h4M16 8l4 4-4 4M20 12H10" />
          </svg>
          Se déconnecter
        </button>
      </div>
    </header>

    <AppBanner v-if="banner" :text="banner.text" :detail="banner.detail" />

    <main
      id="contenu"
      ref="main"
      tabindex="-1"
      class="mx-auto w-full max-w-5xl px-4 pt-6 pb-28 outline-none lg:col-start-2 lg:row-start-2 lg:px-8 lg:pt-8 lg:pb-12 xl:max-w-7xl"
    >
      <RouterView :key="route.path" />
    </main>
  </div>
</template>
