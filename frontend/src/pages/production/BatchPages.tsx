import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatDateTime } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated, Product } from '../../types'
import { BATCH_STATUS_LABEL, BATCH_STATUS_TONE, type ProductionBatch, type ProductionPlan } from '../../types-phase3'

export function BatchForm() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [products, setProducts] = useState<Product[]>([])
  const [plan, setPlan] = useState<ProductionPlan | null>(null)
  const [product, setProduct] = useState('')
  const [qty, setQty] = useState('')
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10))
  const [time, setTime] = useState('')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } }).then((r) => setProducts(r.data.results)).catch(() => {})
    const planId = params.get('plan')
    if (planId) {
      api.get<ProductionPlan>(`/production/plans/${planId}/`).then((r) => {
        setPlan(r.data)
        setProduct(String(r.data.product))
        setQty(String(Number(r.data.planned_qty)))
        setDate(r.data.production_date)
      }).catch(() => {})
    }
  }, [params])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    if (!product || !(Number(qty) > 0)) {
      setError('Choose a product and a planned quantity greater than zero.')
      return
    }
    setBusy(true)
    try {
      const { data } = await api.post<ProductionBatch>('/production/batches/', {
        product: Number(product),
        planned_qty: qty,
        manufacturing_date: date,
        manufacturing_time: time || null,
        plan: plan?.id ?? null,
        notes,
      })
      push(`Batch ${data.batch_number} created.`)
      navigate(`/production/batches/${data.id}`)
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not create the batch.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="New production batch" description="The batch number and expiry date are set automatically from the product's shelf life." actions={<Link to="/production"><Button variant="outline">Cancel</Button></Link>} />
      <form onSubmit={submit} className="space-y-6">
        {error && <ErrorBox message={error} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          {plan && <div className="md:col-span-2 rounded-md bg-cream px-4 py-2 text-sm">For plan <span className="font-mono">{plan.plan_number}</span></div>}
          <Field label="Product">
            <Select value={product} onChange={(e) => setProduct(e.target.value)} disabled={!!plan}>
              <option value="">Select product</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
            </Select>
          </Field>
          <Field label="Planned quantity"><Input inputMode="decimal" value={qty} onChange={(e) => setQty(e.target.value)} /></Field>
          <Field label="Manufacturing date"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
          <Field label="Manufacturing time"><Input type="time" value={time} onChange={(e) => setTime(e.target.value)} /></Field>
          <div className="md:col-span-2"><Field label="Notes"><Textarea value={notes} onChange={(e) => setNotes(e.target.value)} /></Field></div>
        </Card>
        <div className="flex justify-end"><Button type="submit" disabled={busy}>{busy ? 'Creating…' : 'Create batch'}</Button></div>
      </form>
    </>
  )
}

export function BatchDetail() {
  const { id } = useParams()
  const push = useToast((s) => s.push)
  const [batch, setBatch] = useState<ProductionBatch | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [actuals, setActuals] = useState<Record<number, string>>({})
  const [output, setOutput] = useState({ actual: '', wastage: '0', notes: '' })
  const [qcNotes, setQcNotes] = useState('')

  function applyBatch(b: ProductionBatch) {
    setBatch(b)
    setActuals(Object.fromEntries(b.consumption.map((c) => [c.raw_material, String(Number(c.planned_qty))])))
  }

  useEffect(() => {
    api.get<ProductionBatch>(`/production/batches/${id}/`).then((r) => applyBatch(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  async function step(path: string, body?: unknown, done?: string) {
    if (!batch) return
    setBusy(true)
    try {
      const { data } = await api.post<ProductionBatch>(`/production/batches/${batch.id}/${path}/`, body ?? {})
      applyBatch(data)
      if (done) push(done)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!batch) return <Spinner />

  const status = batch.status

  return (
    <>
      <PageHeader
        title={batch.batch_number}
        description={`${batch.product_sku} · ${batch.product_name}`}
        actions={
          <>
            <Link to="/production"><Button variant="outline">Back</Button></Link>
            {status === 'PLANNED' && (
              <>
                <Button onClick={() => step('start', undefined, 'Batch started. Raw materials are allocated.')} disabled={busy}>Start batch</Button>
                <Button variant="danger" onClick={() => window.confirm('Cancel this batch?') && step('cancel', undefined, 'Batch cancelled.')} disabled={busy}>Cancel</Button>
              </>
            )}
          </>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-4 text-sm">
        <Badge tone={BATCH_STATUS_TONE[status]}>{BATCH_STATUS_LABEL[status]}</Badge>
        <span>Made {formatDate(batch.manufacturing_date)}{batch.manufacturing_time ? ` at ${batch.manufacturing_time.slice(0, 5)}` : ''}</span>
        <span className="font-medium">Expires {formatDate(batch.expiry_date)} ({batch.days_to_expiry} days)</span>
        {batch.plan_number && <span className="text-stone-500">Plan {batch.plan_number}</span>}
        {batch.started_at && <span className="text-stone-500">Started {formatDateTime(batch.started_at)}</span>}
        {batch.completed_at && <span className="text-stone-500">Completed {formatDateTime(batch.completed_at)}</span>}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Raw material consumption</div>
          {batch.consumption.length === 0 ? (
            <p className="p-5 text-sm text-stone-500">Allocated when the batch starts.</p>
          ) : (
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Material</th><th className="px-4 py-3 text-right">Planned</th><th className="px-4 py-3 text-right">Actual</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {batch.consumption.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-2"><span className="font-mono text-xs">{c.raw_material_code}</span> {c.raw_material_name}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(c.planned_qty)} {c.unit}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{batch.consumption_posted ? `${Number(c.actual_qty)} ${c.unit}` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="grid gap-4 border-t border-stone-200 px-5 py-4 text-sm sm:grid-cols-3">
            <div><div className="text-xs uppercase text-stone-500">Planned output</div><div className="mt-1 font-semibold">{Number(batch.planned_qty)} {batch.unit}</div></div>
            <div><div className="text-xs uppercase text-stone-500">Actual output</div><div className="mt-1 font-semibold">{Number(batch.actual_qty)} {batch.unit}</div></div>
            <div><div className="text-xs uppercase text-stone-500">Wastage</div><div className="mt-1 font-semibold">{Number(batch.wastage_qty)} {batch.unit}</div></div>
          </div>
        </Card>

        <div className="space-y-6">
          {status === 'IN_PROGRESS' && !batch.consumption_posted && (
            <Card className="p-5">
              <h2 className="font-semibold text-stone-800">1. Record consumption</h2>
              <p className="mb-3 text-xs text-stone-500">Change any quantity that differs from plan. Stock is deducted when you save. This can be done once.</p>
              <div className="space-y-3">
                {batch.consumption.map((c) => (
                  <Field key={c.id} label={`${c.raw_material_code} (${c.unit})`}>
                    <Input inputMode="decimal" value={actuals[c.raw_material] ?? ''} onChange={(e) => setActuals({ ...actuals, [c.raw_material]: e.target.value })} />
                  </Field>
                ))}
              </div>
              <Button className="mt-4 w-full" disabled={busy} onClick={() => step('consumption', { lines: Object.entries(actuals).map(([m, q]) => ({ raw_material: Number(m), actual_qty: q })) }, 'Consumption recorded.')}>Save consumption</Button>
            </Card>
          )}

          {status === 'IN_PROGRESS' && batch.consumption_posted && (
            <Card className="p-5">
              <h2 className="font-semibold text-stone-800">2. Record output</h2>
              <p className="mb-3 text-xs text-stone-500">Output goes to quality check. It is not sellable until the batch is completed.</p>
              <div className="space-y-3">
                <Field label={`Actual output (${batch.unit})`}><Input inputMode="decimal" value={output.actual} onChange={(e) => setOutput({ ...output, actual: e.target.value })} /></Field>
                <Field label={`Wastage (${batch.unit})`}><Input inputMode="decimal" value={output.wastage} onChange={(e) => setOutput({ ...output, wastage: e.target.value })} /></Field>
                <Field label="Notes"><Textarea value={output.notes} onChange={(e) => setOutput({ ...output, notes: e.target.value })} /></Field>
              </div>
              <Button className="mt-4 w-full" disabled={busy || !output.actual} onClick={() => step('output', { actual_qty: output.actual, wastage_qty: output.wastage || '0', notes: output.notes }, 'Output recorded. Sent to quality check.')}>Record output</Button>
            </Card>
          )}

          {status === 'QUALITY_CHECK' && batch.qc_status === 'PENDING' && (
            <Card className="p-5">
              <h2 className="font-semibold text-stone-800">3. Quality check</h2>
              <Field label="QC notes"><Textarea value={qcNotes} onChange={(e) => setQcNotes(e.target.value)} /></Field>
              <div className="mt-4 grid grid-cols-2 gap-3">
                <Button disabled={busy} onClick={() => step('quality', { passed: true, notes: qcNotes }, 'Quality check passed.')}>Pass</Button>
                <Button variant="danger" disabled={busy} onClick={() => window.confirm('Reject this batch? It will not be added to stock.') && step('quality', { passed: false, notes: qcNotes }, 'Batch rejected.')}>Reject</Button>
              </div>
            </Card>
          )}

          {status === 'QUALITY_CHECK' && batch.qc_status === 'PASSED' && (
            <Card className="p-5">
              <h2 className="font-semibold text-stone-800">4. Complete batch</h2>
              <p className="mb-3 text-xs text-stone-500">Adds {Number(batch.actual_qty)} {batch.unit} of finished goods to the main warehouse.</p>
              <Button className="w-full" disabled={busy} onClick={() => step('complete', undefined, 'Batch completed. Finished goods added to stock.')}>Complete and add to stock</Button>
            </Card>
          )}

          {(batch.qc_status !== 'PENDING') && (
            <Card className="p-5 text-sm">
              <div className="font-semibold text-stone-800">Quality</div>
              <div className="mt-1">Result: <Badge tone={batch.qc_status === 'PASSED' ? 'green' : 'red'}>{batch.qc_status === 'PASSED' ? 'Passed' : 'Failed'}</Badge></div>
              {batch.qc_by_name && <div className="mt-1 text-stone-500">By {batch.qc_by_name}{batch.qc_at ? ` · ${formatDateTime(batch.qc_at)}` : ''}</div>}
              {batch.qc_notes && <p className="mt-2 text-stone-600">{batch.qc_notes}</p>}
            </Card>
          )}
          {batch.notes && <Card className="p-5 text-sm text-stone-600">{batch.notes}</Card>}
        </div>
      </div>
      {busy && <p className="mt-4 text-sm text-stone-500">Saving…</p>}
    </>
  )
}
