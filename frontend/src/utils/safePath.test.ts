import { describe, expect, it } from 'vitest'
import { safePath } from './safePath'

describe('safePath', () => {
  it('garde une adresse locale, requête comprise', () => {
    expect(safePath('/tickets?page=2')).toBe('/tickets?page=2')
  })

  it.each([
    undefined,
    ['/a'],
    '',
    'https://autre.site',
    '//autre.site',
    '/\\autre.site',
    'tickets',
  ])('renvoie à l’accueil pour %j', (value) => {
    expect(safePath(value)).toBe('/')
  })
})
