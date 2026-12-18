import { mount, flushPromises } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { expect, test, vi } from 'vitest'
import * as api from '@/api'
import EmailReviewView from './EmailReviewView.vue'

vi.mock('@/api', async (original) => ({
  ...(await original<typeof import('@/api')>()),
  getEmail: vi.fn(),
  getMeta: vi
    .fn()
    .mockResolvedValue({ data_mode: 'demo', email_mode: 'simulation', today: '2026-12-17' }),
}))

test('un email envoyé s’affiche en texte, sans champ ni alerte', async () => {
  vi.mocked(api.getEmail).mockResolvedValue({
    id: 1,
    ticket_id: 7,
    kind: 'envoi_devis',
    status: 'envoye',
    recipient: 'durand@example.com',
    subject: 'Votre devis',
    body: 'Bonjour Mme Durand',
    sent_at: '2026-12-17T10:00:00+01:00',
    simulated: true,
    amount_ht: { value: 1200, raw: null, missing: null },
    tva_pct: { value: 10, raw: null, missing: null },
    sources: [],
    alerts: [{ level: 'attention', code: 'x', text: 'Alerte ancienne' }],
    version: 3,
    validated_at: null,
    error: null,
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: {} }],
  })
  const wrapper = mount(EmailReviewView, {
    props: { id: '1' },
    global: { plugins: [createPinia(), router] },
  })
  await flushPromises()
  expect(wrapper.find('input').exists()).toBe(false)
  expect(wrapper.find('textarea').exists()).toBe(false)
  expect(wrapper.text()).toContain('durand@example.com')
  expect(wrapper.text()).toContain('Bonjour Mme Durand')
  expect(wrapper.text()).not.toContain('À vérifier')
})
