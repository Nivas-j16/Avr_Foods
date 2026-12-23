import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatDateTime, formatMoney } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { PurchaseOrder } from '../../types'
import { PURCHASE_STATUS_LABEL, PURCHASE_STATUS_TONE } from '../orders/orderStatus'

interface ReceiveForm {
  received_date: string
  notes: string
  quantities: Record<string, string>
}

export function PurchaseDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [po, setPo] = useState<PurchaseOrder | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [receiveError, setReceiveError] = useState<string | null>(null)

  const load = useCallback(() => {
    api.get<PurchaseOrder>(`/purchases/${id}/`).then((r) => setPo(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  useEffect(() => { load() }, [load])

  const { register, handleSubmit, reset } = useForm<ReceiveForm>({
    defaultValues: { received_date: new Date().toISOString().slice(0, 10), notes: '', quantities: {} },
  })

  // Reset the receive form whenever the purchase changes (pending quantities change after each receipt)
  useEffect(() => {
    if (!po) return
    const quantities: Record<string, string> = {}
    po.lines.forEach((l) => { quantities[String(l.id)] = '' })
    reset({ received_date: new Date().toISOString().slice(0, 10), notes: '', quantities })
  }, [po, reset])

  async function act(action: 'order' | 'cancel', question: string) {
    if (!po || !window.confirm(question)) return
    setBusy(true)
    try {
      const { data } = await api.post<PurchaseOrder>(`/purchases/${po.id}/${action}/`)
      setPo(data)
      push(action === 'order' ? 'Purchase placed with supplier.' : 'Purchase cancelled.')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  async function deleteDraft() {
    if (!po || !window.confirm('Delete this draft purchase?')) return
    try {
      await api.delete(`/purchases/${po.id}/`)
      push('Draft deleted.')
      navigate('/purchases')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  async function onReceive(values: ReceiveForm) {
    if (!po) return
    setReceiveError(null)
    const lines = Object.entries(values.quantities)
      .filter(([, q]) => q && Number(q) > 0)
      .map(([poItem, q]) => ({ po_item: Number(poItem), quantity: q }))
    if (lines.length === 0) {
      setReceiveError('Enter the quantity received for at least one material.')
      return
    }
    setBusy(true)
    try {
      const { data } = await api.post(`/purchases/${po.id}/receive/`, {
        received_date: values.received_date,
        notes: values.notes,
        lines,
      })
      setPo(data.purchase_order)
      push(`Goods received (${data.receipt.grn_number}).`)
    } catch (e) {
      setReceiveError(apiErrorMessage(e, 'Could not record the receipt.'))
    } finally {
      setBusy(false)
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!po) return <Spinner />

  const isDraft = po.status === 'DRAFT'
  const canReceive = po.status === 'ORDERED' || po.status === 'PARTIALLY_RECEIVED'
  const canCancel = po.status === 'DRAFT' || po.status === 'ORDERED'

  return (
    <>
      <PageHeader
        title={po.po_number ?? 'Draft purchase'}
        description={`${po.supplier_name} · ${po.supplier_code ?? ''}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/purchases')}>Back</Button>
            {isDraft && <Link to={`/purchases/${po.id}/edit`}><Button variant="outline">Edit</Button></Link>}
            {isDraft && <Button onClick={() => act('order', 'Place this purchase order with the supplier?')} disabled={busy}>Place order</Button>}
            {isDraft && <Button variant="danger" onClick={deleteDraft} disabled={busy}>Delete draft</Button>}
            {!isDraft && canCancel && <Button variant="danger" onClick={() => act('cancel', 'Cancel this purchase order?')} disabled={busy}>Cancel purchase</Button>}
          </>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Badge tone={PURCHASE_STATUS_TONE[po.status]}>{PURCHASE_STATUS_LABEL[po.status]}</Badge>
        <span className="text-sm text-stone-500">Purchase date {formatDate(po.purchase_date)} · Expected {formatDate(po.expected_delivery_date)}</span>
        {po.ordered_at && <span className="text-sm text-stone-500">Placed {formatDateTime(po.ordered_at)}</span>}
      </div>

      <Card className="mb-6">
        <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Materials</div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-stone-200 text-sm">
            <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-4 py-3">Material</th>
                <th className="px-4 py-3 text-right">Ordered</th>
                <th className="px-4 py-3 text-right">Received</th>
                <th className="px-4 py-3 text-right">Pending</th>
                <th className="px-4 py-3 text-right">Rate</th>
                <th className="px-4 py-3 text-right">Taxable</th>
                <th className="px-4 py-3 text-right">GST</th>
                <th className="px-4 py-3 text-right">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 bg-white">
              {po.lines.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-3"><div className="font-medium text-stone-800">{l.material_name}</div><div className="font-mono text-xs text-stone-500">{l.material_code}</div></td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.quantity)} {l.unit}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.received_qty)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.pending_qty)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatMoney(l.rate)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatMoney(l.taxable_amount)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatMoney(l.gst_amount)} <span className="text-xs text-stone-400">({Number(l.gst_percent)}%)</span></td>
                  <td className="px-4 py-3 text-right tabular-nums font-medium">{formatMoney(l.line_total)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="bg-cream/50 text-sm">
              <tr><td colSpan={5} /><td className="px-4 py-2 text-right text-stone-600">{formatMoney(po.taxable_total)}</td><td className="px-4 py-2 text-right text-stone-600">{formatMoney(po.gst_total)}</td><td className="px-4 py-2 text-right font-semibold text-forest">{formatMoney(po.grand_total)}</td></tr>
            </tfoot>
          </table>
        </div>
      </Card>

      {canReceive && (
        <Card className="mb-6 p-6">
          <h2 className="mb-1 font-semibold text-stone-800">Record goods received</h2>
          <p className="mb-4 text-xs text-stone-500">Enter what arrived now. You can receive in several deliveries; quantities cannot exceed what is pending.</p>
          {receiveError && <div className="mb-4"><ErrorBox message={receiveError} /></div>}
          <form onSubmit={handleSubmit(onReceive)} className="space-y-4">
            <div className="grid gap-4 md:grid-cols-3">
              {po.lines.filter((l) => Number(l.pending_qty) > 0).map((l) => (
                <Field key={l.id} label={`${l.material_name} (pending ${Number(l.pending_qty)} ${l.unit})`}>
                  <Input inputMode="decimal" placeholder="0" {...register(`quantities.${l.id}`)} />
                </Field>
              ))}
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              <Field label="Received date"><Input type="date" {...register('received_date')} /></Field>
              <div className="md:col-span-2"><Field label="Delivery notes"><Textarea {...register('notes')} /></Field></div>
            </div>
            <div className="flex justify-end">
              <Button type="submit" disabled={busy}>{busy ? 'Recording…' : 'Record receipt'}</Button>
            </div>
          </form>
        </Card>
      )}

      <Card className="p-5">
        <h2 className="mb-3 font-semibold text-stone-800">Goods receipts</h2>
        {po.receipts.length === 0 && <p className="text-sm text-stone-500">No goods received yet.</p>}
        <ul className="space-y-3 text-sm">
          {po.receipts.map((r) => (
            <li key={r.id} className="rounded-md bg-cream/60 p-3">
              <div className="flex justify-between">
                <span className="font-mono text-xs">{r.grn_number}</span>
                <span className="text-stone-500">{formatDate(r.received_date)}{r.received_by_name ? ` · ${r.received_by_name}` : ''}</span>
              </div>
              <ul className="mt-2 text-stone-700">
                {r.lines.map((ln) => <li key={ln.id}>{ln.material_code}: {Number(ln.quantity)}</li>)}
              </ul>
              {r.notes && <p className="mt-1 text-stone-500">{r.notes}</p>}
            </li>
          ))}
        </ul>
      </Card>
    </>
  )
}
