import { createRouter, createWebHistory } from 'vue-router'
import { APP_NAME } from '@/constants/labels'

declare module 'vue-router' {
  interface RouteMeta {
    title: string
    /** Page sans navigation (connexion). */
    bare?: boolean
  }
}

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (to, from, saved) =>
    saved ?? (to.path !== from.path || to.query.page !== from.query.page ? { top: 0 } : undefined),
  routes: [
    {
      path: '/',
      name: 'dashboard',
      meta: { title: 'Accueil' },
      component: () => import('@/views/DashboardView.vue'),
    },
    {
      path: '/tickets',
      name: 'tickets',
      meta: { title: 'Tickets' },
      component: () => import('@/views/TicketListView.vue'),
    },
    {
      path: '/tickets/:id',
      name: 'ticket',
      meta: { title: 'Ticket' },
      component: () => import('@/views/TicketDetailView.vue'),
      props: true,
    },
    {
      path: '/emails',
      name: 'emails',
      meta: { title: 'Emails' },
      component: () => import('@/views/EmailListView.vue'),
    },
    {
      path: '/emails/:id',
      name: 'email',
      meta: { title: 'Relire un email' },
      component: () => import('@/views/EmailReviewView.vue'),
      props: true,
    },
    {
      path: '/pre-devis',
      name: 'pre-devis',
      meta: { title: 'Pré-devis' },
      component: () => import('@/views/PreDevisView.vue'),
    },
    {
      path: '/assistant',
      name: 'assistant',
      meta: { title: 'Assistant' },
      component: () => import('@/views/AssistantView.vue'),
    },
    {
      path: '/importer',
      name: 'importer',
      meta: { title: 'Importer' },
      component: () => import('@/views/ImportView.vue'),
    },
    {
      path: '/mesures',
      name: 'mesures',
      meta: { title: 'Mesures' },
      component: () => import('@/views/MesuresView.vue'),
    },
    {
      path: '/connexion',
      name: 'login',
      meta: { title: 'Connexion', bare: true },
      component: () => import('@/views/LoginView.vue'),
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      meta: { title: 'Page introuvable' },
      component: () => import('@/views/NotFoundView.vue'),
    },
  ],
})

// Les vues au titre dynamique (ticket, email) le remplacent ensuite avec usePageTitle.
router.afterEach((to) => {
  document.title = `${to.meta.title} · ${APP_NAME}`
})
