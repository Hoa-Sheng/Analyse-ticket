import { mount } from '@vue/test-utils'
import { expect, test } from 'vitest'
import type { Known } from '@/api'
import KnownValue from './KnownValue.vue'

test('une TVA inconnue n’affiche aucun taux, ni 0', () => {
  const known = {
    value: null,
    raw: '20',
    missing: {
      information: 'x',
      reason: 'Produit inconnu.',
      question: 'Quel produit ?',
      input: 'texte',
      choices: [],
    },
  } as Known<number>
  const text = mount(KnownValue, { props: { known, kind: 'rate', full: true } }).text()
  expect(text).toContain('Inconnu')
  expect(text).toContain('Quel produit\u00a0?')
  expect(text).not.toContain('%')
  expect(text).not.toMatch(/\b0\b/)
})

test('un montant connu porte la mention HT', () => {
  const known = { value: 1548.72, raw: null, missing: null }
  expect(mount(KnownValue, { props: { known, kind: 'amount' } }).text()).toMatch(/1\s548,72\s€\sHT/)
})
