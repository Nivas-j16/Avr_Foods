import { describe, expect, it } from 'vitest'
import { defaultEmailMessage } from './InvoiceDetail'

describe('defaultEmailMessage', () => {
  it('asks for payment with the due date while a balance is due', () => {
    const msg = defaultEmailMessage({ balance_due: '945.00', due_date: '2027-01-23' })
    expect(msg).toContain('Kindly arrange the payment on or before')
  })

  it('leaves out the date when there is no due date', () => {
    expect(defaultEmailMessage({ balance_due: '10', due_date: null })).toContain('Kindly arrange the payment.')
  })

  it('thanks the customer once the invoice is paid', () => {
    expect(defaultEmailMessage({ balance_due: '0.00', due_date: '2027-01-23' })).toContain('Thank you for your payment')
  })
})
