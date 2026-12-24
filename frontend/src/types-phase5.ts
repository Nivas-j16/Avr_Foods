export type InvoiceStatus = 'DRAFT' | 'FINALIZED' | 'CANCELLED'

export interface InvoiceItem {
  id: number
  product: number
  sales_order_item: number | null
  product_sku: string
  product_name: string
  hsn_code: string
  unit: string
  quantity: string
  unit_price: string
  discount_percent: string
  gross_amount: string
  discount_amount: string
  taxable_amount: string
  gst_percent: string
  cgst_amount: string
  sgst_amount: string
  igst_amount: string
  line_total: string
}

export interface InvoiceEmail {
  id: number
  to: string
  cc: string
  sent_by_name: string
  sent_at: string
}

export interface Invoice {
  id: number
  invoice_number: string | null
  fy_label: string
  status: InvoiceStatus
  payment_status: 'NOT_ISSUED' | 'CANCELLED' | 'PAID' | 'PARTIALLY_PAID' | 'UNPAID' | 'OVERDUE'
  invoice_date: string
  due_date: string | null
  customer: number
  customer_name: string
  customer_code: string | null
  customer_email: string
  sales_order: number | null
  order_number: string | null
  billing_name: string
  billing_address: string
  customer_gstin: string
  place_of_supply: string
  supply_type: 'INTRA' | 'INTER'
  delivery_address: string
  terms: string
  subtotal: string
  discount_total: string
  taxable_total: string
  cgst_total: string
  sgst_total: string
  igst_total: string
  gst_total: string
  round_off: string
  grand_total: string
  amount_in_words: string
  amount_paid: string
  balance_due: string
  notes: string
  finalized_at: string | null
  cancelled_at: string | null
  cancel_reason: string
  emails: InvoiceEmail[]
  items: InvoiceItem[]
}

export interface CompanySettings {
  legal_name: string
  address: string
  state: string
  pin_code: string
  gstin: string
  phone: string
  email: string
  logo: string | null
  bank_name: string
  bank_account_number: string
  bank_ifsc: string
  bank_branch: string
  invoice_prefix: string
  financial_year_start_month: number
  invoice_terms: string
  invoice_footer: string
  signatory_name: string
  signatory_designation: string
}

export const INVOICE_STATUS_LABEL: Record<InvoiceStatus, string> = {
  DRAFT: 'Draft',
  FINALIZED: 'Finalized',
  CANCELLED: 'Cancelled',
}

const PAYMENT_LABEL: Record<Invoice['payment_status'], string> = {
  NOT_ISSUED: 'Not issued',
  CANCELLED: 'Cancelled',
  PAID: 'Paid',
  PARTIALLY_PAID: 'Partially Paid',
  UNPAID: 'Unpaid',
  OVERDUE: 'Overdue',
}

/** Payment status comes from the server (amounts and due date). Payments are recorded in Payments. */
export function paymentLabel(inv: Invoice): string {
  return PAYMENT_LABEL[inv.payment_status]
}
