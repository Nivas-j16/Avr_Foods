export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface Role {
  id: number
  code: string
  name: string
  description?: string
}

export interface CurrentUser {
  id: number
  username: string
  full_name: string
  role: Role | null
  is_super_admin: boolean
}

export interface ProductCategory {
  id: number
  code: string
  name: string
}

export type ProductUnitCode = 'KG' | 'PACK' | 'BOX' | 'NOS'

export interface ProductUnit {
  id?: number
  unit: ProductUnitCode
  conversion_to_base: string
  is_default: boolean
}

export interface Product {
  id: number
  sku: string
  name: string
  hsn_code: string
  category: number
  category_name: string
  description: string
  image: string | null
  unit: ProductUnitCode
  standard_purchase_cost: string
  standard_selling_price: string
  gst_percent: string
  minimum_stock_level: string
  shelf_life_days: number
  storage_instructions: string
  is_active: boolean
  units: ProductUnit[]
  created_at: string
  updated_at: string
}

export interface PriceHistoryEntry {
  id: number
  standard_purchase_cost: string
  standard_selling_price: string
  gst_percent: string
  effective_from: string
  changed_by: number | null
}

export type CustomerType = 'SUPERMARKET' | 'RETAIL' | 'HOTEL' | 'DISTRIBUTOR' | 'WHOLESALER' | 'OTHER'

export interface CustomerAddress {
  id?: number
  label: string
  address: string
  state: string
  pin_code: string
  is_default_delivery: boolean
}

export interface Customer {
  id: number
  customer_code: string | null
  company_name: string
  customer_type: CustomerType
  contact_person: string
  mobile: string
  email: string
  gstin: string
  state: string
  pin_code: string
  billing_address: string
  credit_limit: string
  payment_terms_days: number
  is_active: boolean
  addresses: CustomerAddress[]
  created_at: string
  updated_at: string
}

export interface CustomerPrice {
  id: number
  product: number
  product_sku: string
  product_name: string
  standard_price: string
  price: string
}

export interface AppUser {
  id: number
  username: string
  first_name: string
  last_name: string
  email: string
  phone: string
  role: number | null
  role_name: string | null
  is_active: boolean
  email_verified: boolean
  last_login: string | null
  date_joined: string
}

export interface DashboardSummary {
  total_customers: number
  active_products: number
  pending_customer_orders: number
  pending_purchases: number
  today_production_qty: string
  pending_production_plans: number
  raw_material_stock_value: string
  finished_goods_stock_value: string
  low_stock_items: number
  expiring_batches: number
  open_dispatches: number
  total_sales: string
  today_sales: string
  month_sales: string
  total_invoices: number
  pending_invoices: number
  outstanding_total: string
  overdue_total: string
  collected_this_month: string
}

export interface Supplier {
  id: number
  code: string | null
  name: string
  contact_person: string
  mobile: string
  email: string
  gstin: string
  address: string
  state: string
  pin_code: string
  supplied_materials: string
  payment_terms_days: number
  is_active: boolean
}

export type RawMaterialCategory = 'RICE' | 'PULSE' | 'SEED_SPICE' | 'SALT' | 'OTHER_INGREDIENT' | 'PACKAGING'
export type RawMaterialUnit = 'KG' | 'LTR' | 'NOS' | 'PACK' | 'BOX'

export interface RawMaterial {
  id: number
  code: string
  name: string
  category: RawMaterialCategory
  unit: RawMaterialUnit
  purchase_rate: string
  gst_percent: string
  minimum_stock_level: string
  is_active: boolean
}

export type OrderStatus =
  | 'DRAFT' | 'CONFIRMED' | 'PENDING_PRODUCTION' | 'IN_PRODUCTION'
  | 'READY_FOR_DISPATCH' | 'DISPATCHED' | 'DELIVERED' | 'CANCELLED'

export interface OrderLine {
  id: number
  product: number
  product_sku: string
  product_name: string
  unit: string
  quantity: string
  unit_price: string
  discount_percent: string
  gross_amount: string
  discount_amount: string
  taxable_amount: string
  qty_produced: string
  qty_dispatched: string
  qty_remaining: string
}

export interface SalesOrder {
  id: number
  order_number: string | null
  customer: number
  customer_name: string
  customer_code: string | null
  delivery_address: number | null
  order_date: string
  delivery_date: string | null
  status: OrderStatus
  notes: string
  subtotal: string
  discount_total: string
  taxable_total: string
  confirmed_at: string | null
  lines: OrderLine[]
  created_at: string
}

export interface PreviewLine {
  product: number
  product_sku: string
  product_name: string
  unit: string
  quantity: string
  unit_price: string
  discount_percent: string
  gross_amount: string
  discount_amount: string
  taxable_amount: string
}

export type PurchaseStatus = 'DRAFT' | 'ORDERED' | 'PARTIALLY_RECEIVED' | 'RECEIVED' | 'CANCELLED'

export interface PurchaseLine {
  id: number
  material: number
  material_code: string
  material_name: string
  unit: string
  quantity: string
  rate: string
  discount_percent: string
  gst_percent: string
  taxable_amount: string
  gst_amount: string
  line_total: string
  received_qty: string
  pending_qty: string
}

export interface GoodsReceipt {
  id: number
  grn_number: string | null
  received_date: string
  notes: string
  received_by_name: string | null
  lines: { id: number; po_item: number; material_code: string; quantity: string }[]
  created_at: string
}

export interface PurchaseOrder {
  id: number
  po_number: string | null
  supplier: number
  supplier_name: string
  supplier_code: string | null
  purchase_date: string
  expected_delivery_date: string | null
  status: PurchaseStatus
  notes: string
  taxable_total: string
  gst_total: string
  grand_total: string
  ordered_at: string | null
  lines: PurchaseLine[]
  receipts: GoodsReceipt[]
  created_at: string
}
