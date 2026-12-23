export type BatchStatus = 'PLANNED' | 'IN_PROGRESS' | 'QUALITY_CHECK' | 'COMPLETED' | 'REJECTED' | 'CANCELLED'
export type QcStatus = 'PENDING' | 'PASSED' | 'FAILED'
export type PlanStatus = 'PLANNED' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED'

export interface ProductionPlan {
  id: number
  plan_number: string | null
  product: number
  product_sku: string
  product_name: string
  unit: string
  planned_qty: string
  production_date: string
  expected_completion_date: string | null
  assigned_to: number | null
  assigned_to_name: string | null
  status: PlanStatus
  notes: string
  batch_count: number
  completed_qty: string
}

export interface Requirement {
  planned_qty: string
  unit: string
  can_start: boolean
  lines: { raw_material: number; code: string; name: string; unit: string; required: string; available: string; shortage: string }[]
}

export interface BatchConsumptionLine {
  id: number
  raw_material: number
  raw_material_code: string
  raw_material_name: string
  unit: string
  planned_qty: string
  actual_qty: string
}

export interface ProductionBatch {
  id: number
  batch_number: string
  plan: number | null
  plan_number: string | null
  product: number
  product_sku: string
  product_name: string
  unit: string
  manufacturing_date: string
  manufacturing_time: string | null
  expiry_date: string
  days_to_expiry: number
  planned_qty: string
  actual_qty: string
  wastage_qty: string
  status: BatchStatus
  qc_status: QcStatus
  qc_notes: string
  qc_by_name: string | null
  qc_at: string | null
  consumption_posted: boolean
  notes: string
  started_at: string | null
  completed_at: string | null
  consumption: BatchConsumptionLine[]
}

export interface RecipeItem {
  id: number
  product: number
  product_sku: string
  product_unit: string
  raw_material: number
  raw_material_code: string
  raw_material_name: string
  raw_material_unit: string
  quantity_per_unit: string
}

export interface RawStock {
  id: number
  material: number
  code: string
  name: string
  category: string
  unit: string
  warehouse: number
  warehouse_code: string
  quantity: string
  minimum_stock_level: string
  purchase_rate: string
  value: string
  is_low: boolean
}

export interface FinishedStock {
  id: number
  batch: number
  batch_number: string
  product: number
  product_sku: string
  product_name: string
  unit: string
  warehouse: number
  warehouse_code: string
  quantity: string
  reserved_qty: string
  available_qty: string
  manufacturing_date: string
  expiry_date: string
  days_to_expiry: number
  value: string
}

export interface Movement {
  id: number
  created_at: string
  item_kind: 'RM' | 'FG'
  raw_material: number | null
  raw_material_code: string | null
  batch: number | null
  batch_number: string | null
  warehouse: number
  warehouse_code: string
  quantity: string
  movement_type: string
  reference: string
  notes: string
  created_by_name: string | null
}

export interface Warehouse {
  id: number
  code: string
  name: string
  address: string
  is_default: boolean
  is_active: boolean
}

export interface StockSummary {
  raw_material_value: string
  finished_goods_value: string
  expiry_warning_days: number
  low_raw_materials: RawStock[]
  low_finished_goods: { product: number; product_sku: string; product_name: string; unit: string; on_hand: string; minimum: string }[]
  expiring_batches: FinishedStock[]
}

export const BATCH_STATUS_LABEL: Record<BatchStatus, string> = {
  PLANNED: 'Planned',
  IN_PROGRESS: 'In Progress',
  QUALITY_CHECK: 'Quality Check',
  COMPLETED: 'Completed',
  REJECTED: 'Rejected',
  CANCELLED: 'Cancelled',
}

export const BATCH_STATUS_TONE: Record<BatchStatus, 'stone' | 'amber' | 'maroon' | 'green' | 'red'> = {
  PLANNED: 'stone',
  IN_PROGRESS: 'amber',
  QUALITY_CHECK: 'maroon',
  COMPLETED: 'green',
  REJECTED: 'red',
  CANCELLED: 'stone',
}

export const PLAN_STATUS_LABEL: Record<PlanStatus, string> = {
  PLANNED: 'Planned',
  IN_PROGRESS: 'In Progress',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
}

export const MOVEMENT_LABEL: Record<string, string> = {
  PURCHASE_INWARD: 'Purchase inward',
  PRODUCTION_CONSUMPTION: 'Production consumption',
  PRODUCTION_OUTPUT: 'Production output',
  DISPATCH: 'Dispatch',
  ADJUSTMENT: 'Adjustment',
  WASTAGE: 'Wastage',
  DAMAGE: 'Damaged',
  TRANSFER_OUT: 'Transfer out',
  TRANSFER_IN: 'Transfer in',
}
