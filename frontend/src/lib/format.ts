export function formatMoney(value: string | number | null | undefined): string {
  const n = Number(value ?? 0)
  return `₹ ${n.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  return new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  return new Date(value).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

export const CUSTOMER_TYPE_LABELS: Record<string, string> = {
  SUPERMARKET: 'Supermarket',
  RETAIL: 'Retail shop',
  HOTEL: 'Hotel / catering',
  DISTRIBUTOR: 'Food distributor',
  WHOLESALER: 'Wholesaler',
  OTHER: 'Other enterprise',
}

export const UNIT_LABELS: Record<string, string> = {
  KG: 'Kilogram (KG)',
  PACK: 'Pack',
  BOX: 'Box',
  NOS: 'Numbers (NOS)',
}

export const UNIT_CODES = ['KG', 'PACK', 'BOX', 'NOS'] as const
