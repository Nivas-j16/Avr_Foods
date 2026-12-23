import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatDateTime, formatMoney } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, PageHeader, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { SalesOrder } from '../../types'
import { CANCELLABLE, ORDER_STATUS_LABEL, ORDER_STATUS_TONE } from './orderStatus'

export function OrderDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [order, setOrder] = useState<SalesOrder | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    api.get<SalesOrder>(`/orders/${id}/`).then((r) => setOrder(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  useEffect(() => { load() }, [load])

  async function act(action: 'confirm' | 'cancel', question: string) {
    if (!order || !window.confirm(question)) return
    setBusy(true)
    try {
      const { data } = await api.post<SalesOrder>(`/orders/${order.id}/${action}/`)
      setOrder(data)
      push(action === 'confirm' ? 'Order confirmed.' : 'Order cancelled.')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  async function deleteDraft() {
    if (!order || !window.confirm('Delete this draft? This cannot be undone.')) return
    try {
      await api.delete(`/orders/${order.id}/`)
      push('Draft deleted.')
      navigate('/orders')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!order) return <Spinner />

  const isDraft = order.status === 'DRAFT'
  const cancellable = CANCELLABLE.includes(order.status)

  return (
    <>
      <PageHeader
        title={order.order_number ?? 'Draft order'}
        description={`${order.customer_name} · ${order.customer_code ?? ''}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/orders')}>Back</Button>
            {isDraft && <Link to={`/orders/${order.id}/edit`}><Button variant="outline">Edit</Button></Link>}
            {isDraft && <Button onClick={() => act('confirm', 'Confirm this order? It will be sent to production planning.')} disabled={busy}>Confirm order</Button>}
            {isDraft && <Button variant="danger" onClick={deleteDraft} disabled={busy}>Delete draft</Button>}
            {!isDraft && cancellable && (
              <Button variant="danger" onClick={() => act('cancel', 'Cancel this order? This cannot be undone.')} disabled={busy}>Cancel order</Button>
            )}
          </>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Badge tone={ORDER_STATUS_TONE[order.status]}>{ORDER_STATUS_LABEL[order.status]}</Badge>
        {order.confirmed_at && <span className="text-sm text-stone-500">Confirmed {formatDateTime(order.confirmed_at)}</span>}
      </div>

      <Card className="mb-6 grid gap-5 p-5 sm:grid-cols-3">
        <Info label="Order date">{formatDate(order.order_date)}</Info>
        <Info label="Delivery date">{formatDate(order.delivery_date)}</Info>
        <Info label="Notes">{order.notes || '—'}</Info>
      </Card>

      <Card className="mb-6">
        <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Products and progress</div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-stone-200 text-sm">
            <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3 text-right">Ordered</th>
                <th className="px-4 py-3 text-right">Produced</th>
                <th className="px-4 py-3 text-right">Dispatched</th>
                <th className="px-4 py-3 text-right">Remaining</th>
                <th className="px-4 py-3 text-right">Rate</th>
                <th className="px-4 py-3 text-right">Disc.</th>
                <th className="px-4 py-3 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 bg-white">
              {order.lines.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-3"><div className="font-medium text-stone-800">{l.product_name}</div><div className="font-mono text-xs text-stone-500">{l.product_sku}</div></td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.quantity)} {l.unit}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.qty_produced)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.qty_dispatched)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.qty_remaining)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatMoney(l.unit_price)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(l.discount_percent)}%</td>
                  <td className="px-4 py-3 text-right tabular-nums font-medium">{formatMoney(l.taxable_amount)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="bg-cream/50 text-sm">
              <tr><td colSpan={7} className="px-4 py-2 text-right text-stone-600">Subtotal</td><td className="px-4 py-2 text-right tabular-nums">{formatMoney(order.subtotal)}</td></tr>
              <tr><td colSpan={7} className="px-4 py-2 text-right text-stone-600">Discount</td><td className="px-4 py-2 text-right tabular-nums">− {formatMoney(order.discount_total)}</td></tr>
              <tr><td colSpan={7} className="px-4 py-2 text-right font-semibold text-maroon">Order value before GST</td><td className="px-4 py-2 text-right font-semibold tabular-nums text-maroon">{formatMoney(order.taxable_total)}</td></tr>
            </tfoot>
          </table>
        </div>
      </Card>
    </>
  )
}

function Info({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-xs uppercase tracking-wide text-stone-500">{label}</div>
      <div className="mt-1 text-sm text-stone-800">{children}</div>
    </div>
  )
}
