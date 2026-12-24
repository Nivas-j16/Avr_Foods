export type PaymentMethod = 'CASH' | 'UPI' | 'BANK_TRANSFER' | 'CHEQUE' | 'OTHER'

export const PAYMENT_METHOD_LABEL: Record<PaymentMethod, string> = {
  CASH: 'Cash',
  UPI: 'UPI (manually received)',
  BANK_TRANSFER: 'Bank transfer',
  CHEQUE: 'Cheque',
  OTHER: 'Other',
}

export interface Allocation {
  id: number
  invoice_id: number
  invoice_number: string
  allocated_amount: string
  created_at: string
}

export interface Payment {
  id: number
  payment_number: string | null
  customer: number
  customer_name: string
  customer_code: string | null
  payment_date: string
  payment_amount: string
  payment_method: PaymentMethod
  method_label: string
  reference_number: string
  notes: string
  recorded_by_name: string | null
  unallocated: string
  allocations: Allocation[]
  is_void: boolean
  void_reason: string
  voided_at: string | null
  created_at: string
}

export interface SupplierPayment {
  id: number
  payment_number: string | null
  supplier: number
  supplier_name: string
  supplier_code: string | null
  payment_date: string
  payment_amount: string
  payment_method: PaymentMethod
  method_label: string
  reference_number: string
  notes: string
  recorded_by_name: string | null
  is_void: boolean
  void_reason: string
}

export interface LedgerRow {
  date: string
  kind: string
  reference: string
  description: string
  debit: string
  credit: string
  balance: string
}

export interface CustomerLedger {
  customer: { id: number; name: string; code: string | null }
  opening: string
  closing: string
  outstanding: string
  rows: LedgerRow[]
}

export interface SupplierPaymentRow {
  kind: 'PAYMENT'
  date: string
  reference: string
  description: string
  amount: string
  total: string
}

// Purchases are not tracked, so a supplier has payments made, not a balance owed.
export interface SupplierLedger {
  supplier: { id: number; name: string; code: string | null }
  paid: string
  opening: string
  closing: string
  rows: SupplierPaymentRow[]
}

export interface ReportColumn {
  key: string
  label: string
  kind: 'text' | 'money' | 'number' | 'percent' | 'date'
}

export interface ReportResult {
  title: string
  filters: string
  columns: ReportColumn[]
  rows: Record<string, string | number | null>[]
  totals: Record<string, string>
}

export interface CatalogEntry {
  key: string
  label: string
  params: string[]
}

export interface CatalogGroup {
  key: string
  label: string
  reports: CatalogEntry[]
}
