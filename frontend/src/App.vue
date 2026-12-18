<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { logout } from '@/api'
import AppBanner from '@/components/AppBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { bannerFor, useMetaStore } from '@/stores/meta'

const metaStore = useMetaStore()
const banner = computed(() => bannerFor(metaStore.meta))

const NAV_ITEMS = [
  { to: '/', label: 'Accueil', exact: true, icon: 'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10' },
  { to: '/tickets', label: 'Tickets', exact: false, icon: 'M4 6h16M4 12h16M4 18h10' },
  { to: '/emails', label: 'Emails', exact: false, icon: 'M3 6h18v12H3zM3 7l9 7 9-7' },
  { to: '/pre-devis', label: 'Pré-devis', exact: false, icon: 'M6 3h9l4 4v14H6zM9 12h7M9 16h7' },
  { to: '/assistant', label: 'Assistant', exact: false, icon: 'M4 4h16v12H11l-5 4v-4H4z' },
  // Sur téléphone, la barre du bas garde 5 liens : l'import se trouve depuis l'accueil.
  {
    to: '/importer',
    label: 'Importer',
    exact: false,
    icon: 'M12 15V3M7 8l5-5 5 5M4 15v6h16v-6',
    desktopOnly: true,
  },
  // Page pour la démonstration : sur ordinateur seulement, la barre du bas mobile garde 5 liens.
  {
    to: '/mesures',
    label: 'Mesures',
    exact: false,
    icon: 'M4 20V10M10 20V4M16 20v-7M2 20h20',
    desktopOnly: true,
  },
]

const main = ref<HTMLElement | null>(null)
const route = useRoute()
const router = useRouter()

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

  <div class="min-h-dvh" :class="{ 'lg:pl-sidebar': !route.meta.bare }">
    <AppBanner v-if="banner" :text="banner.text" :detail="banner.detail" />

    <main
      id="contenu"
      ref="main"
      tabindex="-1"
      class="mx-auto max-w-5xl xl:max-w-7xl px-4 py-6 pb-28 outline-none lg:px-8 lg:pb-10"
    >
      <div v-if="!route.meta.bare" class="mb-4 flex justify-end">
        <BaseButton variant="secondary" @click="signOut">Se déconnecter</BaseButton>
      </div>
      <RouterView :key="route.path" />
    </main>

    <nav
      v-if="!route.meta.bare"
      aria-label="Navigation principale"
      class="bg-ardoise text-surface pb-[env(safe-area-inset-bottom)] fixed inset-x-0 bottom-0 z-20 [--focus-color:var(--color-surface)] lg:inset-y-0 lg:right-auto lg:w-sidebar lg:pb-0"
    >
      <p class="hidden items-center gap-3 px-5 pt-6 pb-8 text-lg font-bold lg:flex">
        <!-- Deux pièces assemblées à mi-bois. -->
        <svg class="size-8 shrink-0" viewBox="0 0 32 32" fill="currentColor" aria-hidden="true">
          <path d="M3 4h9v8h8v8h-8v8H3z" />
          <path d="M14 4h15v24H14v-6h8V10h-8z" opacity=".55" />
        </svg>
        Ateliers Michel
      </p>
      <ul class="grid grid-cols-5 lg:block lg:px-3">
        <li
          v-for="item in NAV_ITEMS"
          :key="item.to"
          :class="{ 'hidden lg:block': 'desktopOnly' in item && item.desktopOnly }"
        >
          <RouterLink
            :to="item.to"
            :exact-active-class="item.exact ? 'is-current' : ''"
            :active-class="item.exact ? '' : 'is-current'"
            class="min-h-nav border-t-4 border-transparent flex flex-col items-center justify-center gap-1 text-[min(0.875rem,4vw)] lg:text-base [&.is-current]:border-surface [&.is-current]:font-bold hover:bg-ardoise-vive lg:[&.is-current]:bg-ardoise-vive lg:min-h-touch lg:mb-1 lg:flex-row lg:justify-start lg:gap-3 lg:rounded-control lg:border-t-0 lg:px-3"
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
  </div>
</template>
