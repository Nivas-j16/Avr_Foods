import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Plus, Trash2 } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Customer, Paginated, Product, SalesOrder } from '../../types'
import type { Invoice } from '../../types-phase5'

interface Line {
  key: number
  product: string
  quantity: string
  discount: string
}

export function NewInvoice() {
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [customers, setCustomers] = useState<Customer[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [orders, setOrders] = useState<SalesOrder[]>([])
  const [customerId, setCustomerId] = useState('')
  const [orderId, setOrderId] = useState('')
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10))
  const [notes, setNotes] = useState('')
  const [lines, setLines] = useState<Line[]>([{ key: 1, product: '', quantity: '', discount: '0' }])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.get<Paginated<Customer>>('/customers/', { params: { is_active: true, page_size: 200 } }),
      api.get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } }),
    ]).then(([c, p]) => {
      setCustomers(c.data.results)
      setProducts(p.data.results)
    }).catch((e) => setError(apiErrorMessage(e))).finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    setOrderId('')
    setOrders([])
    if (!customerId) return
    api.get<Paginated<SalesOrder>>('/orders/', { params: { customer: customerId, page_size: 100 } })
      .then((r) => setOrders(r.data.results.filter((o) => o.status !== 'CANCELLED' && o.status !== 'DRAFT')))
      .catch(() => {})
  }, [customerId])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    if (!customerId) return setError('Choose a customer.')
    setBusy(true)
    try {
      let invoice: Invoice
      if (orderId) {
        // Invoice what has been dispatched on the order and not yet invoiced.
        const { data } = await api.post<Invoice>('/billing/invoices/from-order/', { sales_order: Number(orderId) })
        invoice = data
        push('Draft invoice created from the order. Review it, then finalize.')
      } else {
        const valid = lines.filter((l) => l.product && Number(l.quantity) > 0)
        if (valid.length === 0) return setError('Add at least one product with a quantity.')
        const { data } = await api.post<Invoice>('/billing/invoices/', {
          customer: Number(customerId),
          invoice_date: date,
          notes,
          lines: valid.map((l) => ({ product: Number(l.product), quantity: l.quantity, discount_percent: l.discount || '0' })),
        })
        invoice = data
        push('Draft invoice created. Review it, then finalize.')
      }
      navigate(`/billing/${invoice.id}`)
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not create the invoice.'))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title="New invoice"
        description="Create a draft. Nothing is numbered until you finalize it."
        actions={<Link to="/billing"><Button variant="outline">Cancel</Button></Link>}
      />
      <form onSubmit={submit} className="space-y-6">
        {error && <ErrorBox message={error} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Customer">
            <Select value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
              <option value="">Select customer</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.company_name} ({c.customer_code})</option>)}
            </Select>
          </Field>
          <Field label="From order" hint="Bills what has been dispatched and not yet invoiced. Leave blank for a direct invoice.">
            <Select value={orderId} onChange={(e) => setOrderId(e.target.value)} disabled={!customerId}>
              <option value="">Direct invoice</option>
              {orders.map((o) => <option key={o.id} value={o.id}>{o.order_number} · {formatDate(o.order_date)} · {o.status.replace(/_/g, ' ').toLowerCase()}</option>)}
            </Select>
          </Field>
          {!orderId && (
            <>
              <Field label="Invoice date"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
              <Field label="Notes"><Input value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
            </>
          )}
        </Card>

        {!orderId && (
          <Card className="p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-semibold text-stone-800">Products</h2>
              <Button type="button" variant="outline" onClick={() => setLines([...lines, { key: Date.now(), product: '', quantity: '', discount: '0' }])}>
                <Plus className="h-4 w-4" /> Add product
              </Button>
            </div>
            <p className="mb-3 text-xs text-stone-500">Prices come from the customer's price list, or the standard price. GST is taken from the product.</p>
            <div className="space-y-3">
              {lines.map((l, i) => (
                <div key={l.key} className="grid items-end gap-3 md:grid-cols-[3fr_1fr_1fr_auto]">
                  <Field label={i === 0 ? 'Product' : undefined}>
                    <Select value={l.product} onChange={(e) => setLines(lines.map((x) => x.key === l.key ? { ...x, product: e.target.value } : x))}>
                      <option value="">Select product</option>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
                    </Select>
                  </Field>
                  <Field label={i === 0 ? 'Quantity' : undefined}>
                    <Input inputMode="decimal" value={l.quantity} onChange={(e) => setLines(lines.map((x) => x.key === l.key ? { ...x, quantity: e.target.value } : x))} />
                  </Field>
                  <Field label={i === 0 ? 'Discount %' : undefined}>
                    <Input inputMode="decimal" value={l.discount} onChange={(e) => setLines(lines.map((x) => x.key === l.key ? { ...x, discount: e.target.value } : x))} />
                  </Field>
                  <Button type="button" variant="ghost" onClick={() => setLines(lines.filter((x) => x.key !== l.key))} disabled={lines.length === 1} aria-label="Remove line">
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              ))}
            </div>
          </Card>
        )}

        <div className="flex justify-end">
          <Button type="submit" disabled={busy}>{busy ? 'Creating…' : 'Create draft'}</Button>
        </div>
      </form>
    </>
  )
}
