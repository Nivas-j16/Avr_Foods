import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatDateTime, formatMoney } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Pagination, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated, RawMaterial } from '../../types'
import { MOVEMENT_LABEL, type FinishedStock, type Movement, type ProductionBatch, type RawStock, type StockSummary, type Warehouse } from '../../types-phase3'

export function StockOverview() {
  const [summary, setSummary] = useState<StockSummary | null>(null)
  const [raw, setRaw] = useState<Paginated<RawStock> | null>(null)
  const [fg, setFg] = useState<Paginated<FinishedStock> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<StockSummary>('/inventory/summary/').then((r) => setSummary(r.data)).catch((e) => setError(apiErrorMessage(e)))
    api.get<Paginated<RawStock>>('/inventory/raw-materials/', { params: { page_size: 200 } }).then((r) => setRaw(r.data)).catch(() => {})
    api.get<Paginated<FinishedStock>>('/inventory/finished-goods/', { params: { page_size: 200 } }).then((r) => setFg(r.data)).catch(() => {})
  }, [])

  return (
    <>
      <PageHeader
        title="Inventory"
        description="Raw material and finished goods stock, with expiry alerts."
        actions={
          <>
            <Link to="/inventory/movements"><Button variant="outline">Stock movements</Button></Link>
            <Link to="/inventory/adjust"><Button>Adjust or transfer</Button></Link>
          </>
        }
      />
      {error && <div className="mb-4"><ErrorBox message={error} /></div>}

      {summary && (
        <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Raw material value" value={formatMoney(summary.raw_material_value)} sub="at purchase rate" />
          <Stat label="Finished goods value" value={formatMoney(summary.finished_goods_value)} sub="at standard cost" />
          <Stat label="Low raw materials" value={String(summary.low_raw_materials.length)} tone={summary.low_raw_materials.length ? 'red' : undefined} />
          <Stat label={`Expiring in ${summary.expiry_warning_days} days`} value={String(summary.expiring_batches.length)} tone={summary.expiring_batches.length ? 'amber' : undefined} />
        </div>
      )}

      {summary && (summary.low_raw_materials.length > 0 || summary.low_finished_goods.length > 0 || summary.expiring_batches.length > 0) && (
        <Card className="mb-6 p-5 text-sm">
          <h2 className="mb-2 font-semibold text-stone-800">Alerts</h2>
          <ul className="space-y-1">
            {summary.low_raw_materials.map((l) => (
              <li key={`rm-${l.id}`}>Low stock: <span className="font-mono text-xs">{l.code}</span> {l.name} — {Number(l.quantity)} {l.unit} (minimum {Number(l.minimum_stock_level)})</li>
            ))}
            {summary.low_finished_goods.map((p) => (
              <li key={`fg-${p.product}`}>Low finished goods: {p.product_name} — {Number(p.on_hand)} {p.unit} (minimum {Number(p.minimum)})</li>
            ))}
            {summary.expiring_batches.map((b) => (
              <li key={`ex-${b.id}`} className={b.days_to_expiry < 0 ? 'text-red-600' : ''}>
                Batch {b.batch_number} ({b.product_name}) {b.days_to_expiry < 0 ? 'has expired' : `expires ${formatDate(b.expiry_date)}`} — {Number(b.quantity)} {b.unit} on hand
              </li>
            ))}
          </ul>
        </Card>
      )}

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Raw materials</div>
          {!raw ? <Spinner /> : raw.results.length === 0 ? <EmptyState message="No raw material stock yet. Add it with a stock adjustment (increase)." /> : (
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Material</th><th className="px-4 py-3">Warehouse</th><th className="px-4 py-3 text-right">On hand</th><th className="px-4 py-3 text-right">Value</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {raw.results.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2"><span className="font-mono text-xs">{r.code}</span> {r.name} {r.is_low && <Badge tone="red">Low</Badge>}</td>
                    <td className="px-4 py-2 text-stone-600">{r.warehouse_code}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(r.quantity)} {r.unit}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatMoney(r.value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card>
          <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Finished goods by batch (earliest expiry first)</div>
          {!fg ? <Spinner /> : fg.results.length === 0 ? <EmptyState message="No finished goods in stock." /> : (
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Batch</th><th className="px-4 py-3">Expiry</th><th className="px-4 py-3 text-right">On hand</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {fg.results.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-2"><div className="font-mono text-xs">{b.batch_number}</div><div className="text-stone-600">{b.product_name}</div></td>
                    <td className={`px-4 py-2 ${b.days_to_expiry < 0 ? 'text-red-600' : b.days_to_expiry <= 7 ? 'text-amber-700' : 'text-stone-600'}`}>
                      {formatDate(b.expiry_date)} <span className="text-xs">({b.days_to_expiry < 0 ? 'expired' : `${b.days_to_expiry} d`})</span>
                    </td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(b.quantity)} {b.unit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>
    </>
  )
}

function Stat({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: 'red' | 'amber' }) {
  return (
    <Card className="p-5">
      <div className="text-sm text-stone-500">{label}</div>
      <div className={`mt-2 text-2xl font-semibold ${tone === 'red' ? 'text-red-600' : tone === 'amber' ? 'text-amber-700' : 'text-forest'}`}>{value}</div>
      {sub && <div className="mt-1 text-xs text-stone-500">{sub}</div>}
    </Card>
  )
}

export function StockMovements() {
  const [data, setData] = useState<Paginated<Movement> | null>(null)
  const [kind, setKind] = useState('')
  const [type, setType] = useState('')
  const [material, setMaterial] = useState('')
  const [materials, setMaterials] = useState<RawMaterial[]>([])
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<RawMaterial>>('/raw-materials/', { params: { page_size: 200 } }).then((r) => setMaterials(r.data.results)).catch(() => {})
  }, [])

  useEffect(() => {
    api.get<Paginated<Movement>>('/inventory/movements/', {
      params: { item_kind: kind || undefined, movement_type: type || undefined, raw_material: material || undefined, page },
    })
      .then((r) => setData(r.data))
      .catch((e) => setError(apiErrorMessage(e, 'Could not load movements.')))
  }, [kind, type, material, page])

  function reset(setter: (v: string) => void) {
    return (v: string) => { setter(v); setPage(1) }
  }

  return (
    <>
      <PageHeader
        title="Stock movements"
        description="Every change to stock, with who made it. Filter by a raw material to see its consumption history."
        actions={<Link to="/inventory"><Button variant="outline">Back to inventory</Button></Link>}
      />
      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-4">
          <Select value={kind} onChange={(e) => reset(setKind)(e.target.value)}>
            <option value="">All items</option>
            <option value="RM">Raw materials</option>
            <option value="FG">Finished goods</option>
          </Select>
          <Select value={type} onChange={(e) => reset(setType)(e.target.value)}>
            <option value="">All movement types</option>
            {Object.entries(MOVEMENT_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
          <Select value={material} onChange={(e) => reset(setMaterial)(e.target.value)}>
            <option value="">All raw materials</option>
            {materials.map((m) => <option key={m.id} value={m.id}>{m.code} · {m.name}</option>)}
          </Select>
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No movements match these filters." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">When</th>
                  <th className="px-4 py-3">Item</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Warehouse</th>
                  <th className="px-4 py-3 text-right">Quantity</th>
                  <th className="px-4 py-3">Reference</th>
                  <th className="px-4 py-3">By</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((m) => (
                  <tr key={m.id}>
                    <td className="whitespace-nowrap px-4 py-2 text-stone-600">{formatDateTime(m.created_at)}</td>
                    <td className="px-4 py-2">{m.item_kind === 'RM' ? <span className="font-mono text-xs">{m.raw_material_code}</span> : <span className="font-mono text-xs">{m.batch_number}</span>}</td>
                    <td className="px-4 py-2">{MOVEMENT_LABEL[m.movement_type] ?? m.movement_type}</td>
                    <td className="px-4 py-2 text-stone-600">{m.warehouse_code}</td>
                    <td className={`px-4 py-2 text-right tabular-nums ${Number(m.quantity) < 0 ? 'text-red-600' : 'text-emerald-700'}`}>{Number(m.quantity) > 0 ? '+' : ''}{Number(m.quantity)}</td>
                    <td className="px-4 py-2 font-mono text-xs text-stone-500">{m.reference}</td>
                    <td className="px-4 py-2 text-stone-600">{m.created_by_name ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pagination page={page} count={data.count} onChange={setPage} />}
      </Card>
    </>
  )
}

export function StockAdjust() {
  const push = useToast((s) => s.push)
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [materials, setMaterials] = useState<RawMaterial[]>([])
  const [batches, setBatches] = useState<ProductionBatch[]>([])
  const [mode, setMode] = useState<'adjust' | 'transfer'>('adjust')
  const [kind, setKind] = useState<'RM' | 'FG'>('RM')
  const [item, setItem] = useState('')
  const [warehouse, setWarehouse] = useState('')
  const [toWarehouse, setToWarehouse] = useState('')
  const [quantity, setQuantity] = useState('')
  const [movementType, setMovementType] = useState('ADJUSTMENT')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get<Warehouse[]>('/inventory/warehouses/').then((r) => {
      setWarehouses(r.data)
      const def = r.data.find((w) => w.is_default) ?? r.data[0]
      if (def) setWarehouse(String(def.id))
    }).catch(() => {})
    api.get<Paginated<RawMaterial>>('/raw-materials/', { params: { is_active: true, page_size: 200 } }).then((r) => setMaterials(r.data.results)).catch(() => {})
    api.get<Paginated<ProductionBatch>>('/production/batches/', { params: { status: 'COMPLETED', page_size: 200 } }).then((r) => setBatches(r.data.results)).catch(() => {})
  }, [])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      if (mode === 'adjust') {
        const body: Record<string, unknown> = {
          item_kind: kind,
          warehouse: Number(warehouse),
          quantity: movementType === 'ADJUSTMENT' ? quantity : `-${Math.abs(Number(quantity))}`,
          movement_type: movementType,
          notes,
        }
        if (kind === 'RM') body.raw_material = Number(item)
        else body.batch = Number(item)
        await api.post('/inventory/adjust/', body)
        push('Stock updated.')
      } else {
        const body: Record<string, unknown> = {
          item_kind: kind,
          from_warehouse: Number(warehouse),
          to_warehouse: Number(toWarehouse),
          quantity,
          notes,
        }
        if (kind === 'RM') body.raw_material = Number(item)
        else body.batch = Number(item)
        await api.post('/inventory/transfer/', body)
        push('Transfer recorded.')
      }
      setQuantity('')
      setNotes('')
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not save the stock change.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="Adjust or transfer stock" description="Record a stock correction, wastage, damage, or a move between warehouses." actions={<Link to="/inventory"><Button variant="outline">Back</Button></Link>} />
      <div className="mb-4 inline-flex rounded-md bg-cream p-1 text-sm">
        {(['adjust', 'transfer'] as const).map((m) => (
          <button key={m} onClick={() => setMode(m)} className={`rounded px-4 py-1.5 font-medium ${mode === m ? 'bg-white text-forest shadow-sm' : 'text-stone-500'}`}>
            {m === 'adjust' ? 'Adjustment / wastage' : 'Transfer'}
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="space-y-6">
        {error && <ErrorBox message={error} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Item type">
            <Select value={kind} onChange={(e) => { setKind(e.target.value as 'RM' | 'FG'); setItem('') }}>
              <option value="RM">Raw material</option>
              <option value="FG">Finished goods (batch)</option>
            </Select>
          </Field>
          <Field label={kind === 'RM' ? 'Raw material' : 'Batch'}>
            <Select value={item} onChange={(e) => setItem(e.target.value)}>
              <option value="">Select</option>
              {kind === 'RM'
                ? materials.map((m) => <option key={m.id} value={m.id}>{m.code} · {m.name}</option>)
                : batches.map((b) => <option key={b.id} value={b.id}>{b.batch_number} · {b.product_name}</option>)}
            </Select>
          </Field>
          <Field label={mode === 'adjust' ? 'Warehouse' : 'From warehouse'}>
            <Select value={warehouse} onChange={(e) => setWarehouse(e.target.value)}>
              {warehouses.map((w) => <option key={w.id} value={w.id}>{w.code} · {w.name}</option>)}
            </Select>
          </Field>
          {mode === 'transfer' ? (
            <Field label="To warehouse">
              <Select value={toWarehouse} onChange={(e) => setToWarehouse(e.target.value)}>
                <option value="">Select</option>
                {warehouses.map((w) => <option key={w.id} value={w.id}>{w.code} · {w.name}</option>)}
              </Select>
            </Field>
          ) : (
            <Field label="Reason">
              <Select value={movementType} onChange={(e) => setMovementType(e.target.value)}>
                <option value="ADJUSTMENT">Stock correction (+/−)</option>
                <option value="WASTAGE">Wastage (removes stock)</option>
                <option value="DAMAGE">Damaged (removes stock)</option>
              </Select>
            </Field>
          )}
          <Field label={mode === 'adjust' && movementType === 'ADJUSTMENT' ? 'Quantity (use − to remove)' : 'Quantity'} hint="In the item's unit">
            <Input inputMode="decimal" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
          </Field>
          <div className="md:col-span-2"><Field label="Notes"><Textarea value={notes} onChange={(e) => setNotes(e.target.value)} /></Field></div>
        </Card>
        <div className="flex justify-end">
          <Button type="submit" disabled={busy || !item || !quantity}>{busy ? 'Saving…' : mode === 'adjust' ? 'Save adjustment' : 'Record transfer'}</Button>
        </div>
      </form>
    </>
  )
}
