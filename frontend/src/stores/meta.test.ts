import { expect, test } from 'vitest'
import { bannerFor } from './meta'

const meta = (data_mode: 'demo' | 'reel', email_mode: 'simulation' | 'smtp') => ({
  data_mode,
  email_mode,
  today: '2026-12-17',
})

test('le bandeau n’affirme rien tant que l’API n’a pas répondu', () => {
  expect(bannerFor(null)).toBeNull()
})

test('démonstration et envoi simulé', () => {
  expect(bannerFor(meta('demo', 'simulation'))).toEqual({
    text: 'Données de démonstration',
    detail: 'Envoi simulé : aucun email ne part',
  })
})

test('un seul des deux modes', () => {
  expect(bannerFor(meta('demo', 'smtp'))).toEqual({
    text: 'Données de démonstration',
    detail: undefined,
  })
  expect(bannerFor(meta('reel', 'simulation'))).toEqual({
    text: 'Envoi simulé : aucun email ne part',
  })
})

test('données réelles et envoi réel : pas de bandeau', () => {
  expect(bannerFor(meta('reel', 'smtp'))).toBeNull()
})
