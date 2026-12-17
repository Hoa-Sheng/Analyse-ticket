import { expect, test } from 'vitest'
import { formatAmount, formatDate, formatRate } from './format'

const plain = (text: string) => text.replace(/\s/g, ' ')

test('formats français', () => {
  expect(plain(formatAmount(1548.72))).toBe('1 548,72 €')
  expect(plain(formatRate(5.5))).toBe('5,5 %')
  expect(formatDate('2026-12-17')).toBe('17/12/2026')
})
