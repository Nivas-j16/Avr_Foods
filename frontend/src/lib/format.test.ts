import { describe, expect, it } from 'vitest'
import { formatDate, formatMoney } from './format'

describe('formatMoney', () => {
  it('uses Indian digit grouping and two decimals', () => {
    expect(formatMoney('1234567.8')).toBe('₹ 12,34,567.80')
    expect(formatMoney(999)).toBe('₹ 999.00')
  })

  it('treats missing values as zero', () => {
    expect(formatMoney(null)).toBe('₹ 0.00')
    expect(formatMoney(undefined)).toBe('₹ 0.00')
  })
})

describe('formatDate', () => {
  it('shows a dash when there is no date', () => {
    expect(formatDate(null)).toBe('—')
  })

  it('formats ISO dates for India', () => {
    expect(formatDate('2026-12-23')).toMatch(/23.*Dec.*2026/)
  })
})
