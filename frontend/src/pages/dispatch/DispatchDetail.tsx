import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatDateTime } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import { DISPATCH_STATUS_LABEL, DISPATCH_STATUS_TONE, type Dispatch } from '../../types-phase4'

export function DispatchDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [d, setD] = useState<Dispatch | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [receivedBy, setReceivedBy] = useState('')
  const [deliveryNotes, setDeliveryNotes] = useState('')
  const [failReason, setFailReason] = useState('')
  const [returnNotes, setReturnNotes] = useState('')

  const load = useCallback(() => {
    api.get<Dispatch>(`/dispatch/${id}/`).then((r) => setD(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  useEffect(() => { load() }, [load])

  async function step(action: string, body: unknown, message: string, confirmText?: string) {
    if (!d) return
    if (confirmText && !window.confirm(confirmText)) return
    setBusy(true)
    try {
      const { data } = await api.post<Dispatch>(`/dispatch/${d.id}/${action}/`, body)
      setD(data)
      push(message)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!d) return <Spinner />

  const status = d.status
  const totalQty = d.items.reduce((s, i) => s + Number(i.quantity), 0)
  const canEditDetails = status === 'PENDING' || status === 'READY'

  return (
    <>
      <PageHeader
        title={d.dispatch_number ?? 'Dispatch'}
        description={`${d.customer_name}${d.order_number ? ` · order ${d.order_number}` : ' · direct dispatch'}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/dispatch')}>Back</Button>
            <Link to={`/dispatch/${d.id}/challan`}><Button variant="outline">Delivery challan</Button></Link>
            {(status === 'PENDING' || status === 'READY') && (
              <Button variant="danger" disabled={busy} onClick={() => step('cancel', {}, 'Dispatch cancelled. Stock released.', 'Cancel this dispatch and release the reserved stock?')}>Cancel</Button>
            )}
          </>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-4 text-sm">
        <Badge tone={DISPATCH_STATUS_TONE[status]}>{DISPATCH_STATUS_LABEL[status]}</Badge>
        <span>Date {formatDate(d.dispatch_date)}</span>
        {d.dispatched_at && <span className="text-stone-500">Left {formatDateTime(d.dispatched_at)}</span>}
        {d.delivered_at && <span className="text-stone-500">Delivered {formatDateTime(d.delivered_at)}</span>}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Items</div>
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Product</th><th className="px-4 py-3">Batch</th><th className="px-4 py-3">Expiry</th><th className="px-4 py-3">Warehouse</th><th className="px-4 py-3 text-right">Quantity</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {d.items.map((i) => (
                  <tr key={i.id}>
                    <td className="px-4 py-2"><span className="font-mono text-xs">{i.product_sku}</span> {i.product_name}</td>
                    <td className="px-4 py-2 font-mono text-xs">{i.batch_number}</td>
                    <td className="px-4 py-2 text-stone-600">{formatDate(i.expiry_date)}</td>
                    <td className="px-4 py-2 text-stone-600">{i.warehouse_code}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(i.quantity)} {i.unit}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot className="bg-cream/50"><tr><td colSpan={4} className="px-4 py-2 text-right font-medium">Total</td><td className="px-4 py-2 text-right font-semibold tabular-nums">{totalQty}</td></tr></tfoot>
            </table>
          </Card>

          <Card className="p-5 text-sm">
            <div className="font-semibold text-stone-800">Delivery to</div>
            <p className="mt-1 whitespace-pre-line text-stone-600">{d.delivery_address_text || '—'}</p>
            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              <div><div className="text-xs uppercase text-stone-500">Vehicle</div><div>{d.vehicle_number || '—'}</div></div>
              <div><div className="text-xs uppercase text-stone-500">Driver</div><div>{d.driver_name || '—'}</div></div>
              <div><div className="text-xs uppercase text-stone-500">Driver contact</div><div>{d.driver_contact || '—'}</div></div>
            </div>
            {canEditDetails && <p className="mt-3 text-xs text-stone-500">Vehicle and driver details can be changed until the vehicle leaves.</p>}
          </Card>

          {(d.received_by || d.failure_reason || d.delivery_notes) && (
            <Card className="p-5 text-sm">
              {d.received_by && <div>Received by <span className="font-medium">{d.received_by}</span></div>}
              {d.failure_reason && <div className="mt-1 text-red-700">Failed: {d.failure_reason}</div>}
              {d.delivery_notes && <div className="mt-1 text-stone-600">{d.delivery_notes}</div>}
            </Card>
          )}
        </div>

        <div className="space-y-4">
          {(status === 'PENDING' || status === 'READY') && (
            <Card className="space-y-3 p-5">
              <h2 className="font-semibold text-stone-800">Load and leave</h2>
              {status === 'PENDING' && <Button variant="outline" className="w-full" disabled={busy} onClick={() => step('ready', {}, 'Marked ready to load.')}>Mark ready to load</Button>}
              <Button className="w-full" disabled={busy} onClick={() => step('dispatch', {}, 'Vehicle dispatched. Stock removed from the warehouse.', 'Dispatch now? The stock will leave the warehouse.')}>Dispatch vehicle</Button>
            </Card>
          )}

          {(status === 'DISPATCHED' || status === 'IN_TRANSIT') && (
            <>
              {status === 'DISPATCHED' && <Button variant="outline" className="w-full" disabled={busy} onClick={() => step('in-transit', {}, 'Marked in transit.')}>Mark in transit</Button>}
              <Card className="space-y-3 p-5">
                <h2 className="font-semibold text-stone-800">Confirm delivery</h2>
                <Field label="Received by" hint="Name of the person who signed for the goods">
                  <Input value={receivedBy} onChange={(e) => setReceivedBy(e.target.value)} />
                </Field>
                <Field label="Notes"><Textarea value={deliveryNotes} onChange={(e) => setDeliveryNotes(e.target.value)} /></Field>
                <Button className="w-full" disabled={busy || !receivedBy.trim()} onClick={() => step('deliver', { received_by: receivedBy, notes: deliveryNotes }, 'Delivery confirmed.')}>Confirm delivered</Button>
              </Card>
              <Card className="space-y-3 p-5">
                <h2 className="font-semibold text-stone-800">Delivery failed</h2>
                <Field label="Reason"><Input value={failReason} onChange={(e) => setFailReason(e.target.value)} placeholder="e.g. Shop closed" /></Field>
                <Button variant="danger" className="w-full" disabled={busy || !failReason.trim()} onClick={() => step('fail', { reason: failReason }, 'Recorded as failed delivery.')}>Mark failed</Button>
              </Card>
            </>
          )}

          {(status === 'FAILED_DELIVERY' || status === 'DELIVERED') && (
            <Card className="space-y-3 p-5">
              <h2 className="font-semibold text-stone-800">Goods returned</h2>
              <p className="text-xs text-stone-500">Unexpired goods go back into stock. Expired goods are recorded but not restocked.</p>
              <Field label="Notes"><Textarea value={returnNotes} onChange={(e) => setReturnNotes(e.target.value)} /></Field>
              <Button variant="danger" className="w-full" disabled={busy} onClick={() => step('return', { notes: returnNotes }, 'Return recorded.', 'Record that the goods came back from the customer?')}>Record return</Button>
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
