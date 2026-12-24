import type { OrderStatus } from '../../types'

export const ORDER_STATUS_LABEL: Record<OrderStatus, string> = {
  DRAFT: 'Draft',
  CONFIRMED: 'Confirmed',
  PENDING_PRODUCTION: 'Pending Production',
  IN_PRODUCTION: 'In Production',
  READY_FOR_DISPATCH: 'Ready for Dispatch',
  DISPATCHED: 'Dispatched',
  DELIVERED: 'Delivered',
  CANCELLED: 'Cancelled',
}

export const ORDER_STATUS_TONE: Record<OrderStatus, 'stone' | 'amber' | 'maroon' | 'green' | 'red'> = {
  DRAFT: 'stone',
  CONFIRMED: 'maroon',
  PENDING_PRODUCTION: 'amber',
  IN_PRODUCTION: 'amber',
  READY_FOR_DISPATCH: 'maroon',
  DISPATCHED: 'green',
  DELIVERED: 'green',
  CANCELLED: 'red',
}

export const CANCELLABLE: OrderStatus[] = ['DRAFT', 'CONFIRMED', 'PENDING_PRODUCTION']
