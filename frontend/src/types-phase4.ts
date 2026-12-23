export type DispatchStatus =
  | 'PENDING' | 'READY' | 'DISPATCHED' | 'IN_TRANSIT' | 'DELIVERED' | 'FAILED_DELIVERY' | 'RETURNED' | 'CANCELLED'

export interface DispatchItem {
  id: number
  order_item: number | null
  product: number
  product_sku: string
  product_name: string
  batch: number
  batch_number: string
  expiry_date: string
  warehouse_code: string
  quantity: string
  unit: string
}

export interface Dispatch {
  id: number
  dispatch_number: string | null
  customer: number
  customer_name: string
  customer_code: string | null
  sales_order: number | null
  order_number: string | null
  delivery_address: number | null
  delivery_address_text: string
  dispatch_date: string
  vehicle_number: string
  driver_name: string
  driver_contact: string
  status: DispatchStatus
  dispatched_at: string | null
  delivered_at: string | null
  received_by: string
  delivery_notes: string
  failure_reason: string
  items: DispatchItem[]
}

export interface Challan {
  dispatch_number: string
  dispatch_date: string
  order_number: string | null
  customer: { code: string | null; name: string; gstin: string }
  delivery_address: string
  vehicle_number: string
  driver_name: string
  driver_contact: string
  lines: { product_sku: string; product_name: string; batch_number: string; expiry_date: string; quantity: string; unit: string }[]
  total_quantity: string
  received_by: string | null
  status: DispatchStatus
}

export const DISPATCH_STATUS_LABEL: Record<DispatchStatus, string> = {
  PENDING: 'Pending',
  READY: 'Ready',
  DISPATCHED: 'Dispatched',
  IN_TRANSIT: 'In Transit',
  DELIVERED: 'Delivered',
  FAILED_DELIVERY: 'Failed Delivery',
  RETURNED: 'Returned',
  CANCELLED: 'Cancelled',
}

export const DISPATCH_STATUS_TONE: Record<DispatchStatus, 'stone' | 'amber' | 'maroon' | 'green' | 'red'> = {
  PENDING: 'stone',
  READY: 'maroon',
  DISPATCHED: 'amber',
  IN_TRANSIT: 'amber',
  DELIVERED: 'green',
  FAILED_DELIVERY: 'red',
  RETURNED: 'red',
  CANCELLED: 'stone',
}
