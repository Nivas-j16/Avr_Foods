import { describe, expect, it } from 'vitest'
import { paymentLabel, type Invoice } from './types-phase5'

const invoice = (payment_status: Invoice['payment_status']) => ({ payment_status }) as Invoice

describe('paymentLabel', () => {
  it('maps every server payment status to a label', () => {
    expect(paymentLabel(invoice('UNPAID'))).toBe('Unpaid')
    expect(paymentLabel(invoice('PARTIALLY_PAID'))).toBe('Partially Paid')
    expect(paymentLabel(invoice('PAID'))).toBe('Paid')
    expect(paymentLabel(invoice('OVERDUE'))).toBe('Overdue')
    expect(paymentLabel(invoice('NOT_ISSUED'))).toBe('Not issued')
    expect(paymentLabel(invoice('CANCELLED'))).toBe('Cancelled')
  })
})
