import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Plus, Trash2 } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Customer, Paginated, Product, SalesOrder } from '../../types'
import type { Dispatch } from '../../types-phase4'
import type { FinishedStock } from '../../types-phase3'

const OPEN = ['CONFIRMED', 'PENDING_PRODUCTION', 'IN_PRODUCTION', 'READY_FOR_DISPATCH']

interface DirectLine {
  key: number
  product: string
  batch: string
  quantity: string
}

interface OrderLineInput {
  order_item: number
  product: number
  label: string
  unit: string
  remaining: number
  quantity: string
}

export function DispatchForm() {
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [customers, setCustomers] = useState<Customer[]>([])
  const [customerId, setCustomerId] = useState('')
  const [orders, setOrders] = useState<SalesOrder[]>([])
  const [orderId, setOrderId] = useState('')
  const [orderLines, setOrderLines] = useState<OrderLineInput[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [stock, setStock] = useState<FinishedStock[]>([])
  const [direct, setDirect] = useState<DirectLine[]>([{ key: 1, product: '', batch: '', quantity: '' }])
  const [dispatchDate, setDispatchDate] = useState(new Date().toISOString().slice(0, 10))
  const [vehicle, setVehicle] = useState('')
  const [driver, setDriver] = useState('')
  const [driverPhone, setDriverPhone] = useState('')
  const [addressId, setAddressId] = useState('')
  const [addresses, setAddresses] = useState<{ id: number; label: string; address: string }[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.get<Paginated<Customer>>('/customers/', { params: { is_active: true, page_size: 200 } }),
      api.get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } }),
      api.get<Paginated<FinishedStock>>('/inventory/finished-goods/', { params: { page_size: 200 } }),
    ])
      .then(([c, p, s]) => {
        setCustomers(c.data.results)
        setProducts(p.data.results)
        setStock(s.data.results.filter((b) => b.available_qty && Number(b.available_qty) > 0))
      })
      .catch((e) => setError(apiErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [])

  // Customer: load its addresses and open orders
  useEffect(() => {
    setOrderId('')
    setOrderLines([])
    setAddresses([])
    setAddressId('')
    setOrders([])
    if (!customerId) return
    api.get<Customer>(`/customers/${customerId}/`).then((r) => setAddresses(r.data.addresses as typeof addresses)).catch(() => {})
    api.get<Paginated<SalesOrder>>('/orders/', { params: { customer: customerId, page_size: 100 } })
      .then((r) => setOrders(r.data.results.filter((o) => OPEN.includes(o.status))))
      .catch(() => {})
  }, [customerId])

  // Order: load its lines with what is still to ship
  useEffect(() => {
    if (!orderId) { setOrderLines([]); return }
    api.get<SalesOrder>(`/orders/${orderId}/`).then((r) => {
      setOrderLines(r.data.lines.map((l) => ({
        order_item: l.id,
        product: l.product,
        label: `${l.product_sku} · ${l.product_name}`,
        unit: l.unit,
        remaining: Number(l.quantity) - Number(l.qty_dispatched),
        quantity: '',
      })).filter((l) => l.remaining > 0))
    }).catch((e) => setError(apiErrorMessage(e)))
  }, [orderId])

  function batchOptions(productId: string) {
    return stock.filter((b) => String(b.product) === productId)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    const lines = orderId
      ? orderLines.filter((l) => Number(l.quantity) > 0).map((l) => ({ product: l.product, order_item: l.order_item, quantity: l.quantity }))
      : direct.filter((l) => l.product && Number(l.quantity) > 0).map((l) => ({
          product: Number(l.product), quantity: l.quantity, ...(l.batch ? { batch: Number(l.batch) } : {}),
        }))
    if (!customerId) return setError('Choose a customer.')
    if (lines.length === 0) return setError(orderId ? 'Enter a quantity to dispatch for at least one line.' : 'Add at least one product with a quantity.')

    setBusy(true)
    try {
      const { data } = await api.post<Dispatch>('/dispatch/', {
        customer: Number(customerId),
        sales_order: orderId ? Number(orderId) : null,
        delivery_address: addressId ? Number(addressId) : null,
        dispatch_date: dispatchDate,
        vehicle_number: vehicle,
        driver_name: driver,
        driver_contact: driverPhone,
        lines: lines.map((l) => ({ ...l, product: l.product })),
      })
      push(`Dispatch ${data.dispatch_number} created. Stock is reserved for it.`)
      navigate(`/dispatch/${data.id}`)
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not create the dispatch.'))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title="New dispatch"
        description="Stock is reserved when you create the dispatch and leaves the warehouse when the vehicle departs."
        actions={<Link to="/dispatch"><Button variant="outline">Cancel</Button></Link>}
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
          <Field label="Against customer order" hint="Leave blank for a direct dispatch">
            <Select value={orderId} onChange={(e) => setOrderId(e.target.value)} disabled={!customerId}>
              <option value="">No order (direct dispatch)</option>
              {orders.map((o) => <option key={o.id} value={o.id}>{o.order_number} · {formatDate(o.order_date)}</option>)}
            </Select>
          </Field>
          <Field label="Delivery address">
            <Select value={addressId} onChange={(e) => setAddressId(e.target.value)} disabled={!customerId}>
              <option value="">Default / billing address</option>
              {addresses.map((a) => <option key={a.id} value={a.id}>{a.label} — {a.address.split('\n')[0]}</option>)}
            </Select>
          </Field>
          <Field label="Dispatch date"><Input type="date" value={dispatchDate} onChange={(e) => setDispatchDate(e.target.value)} /></Field>
          <Field label="Vehicle number"><Input value={vehicle} onChange={(e) => setVehicle(e.target.value.toUpperCase())} placeholder="TN 09 AB 1234" /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Driver name"><Input value={driver} onChange={(e) => setDriver(e.target.value)} /></Field>
            <Field label="Driver contact"><Input inputMode="tel" value={driverPhone} onChange={(e) => setDriverPhone(e.target.value)} /></Field>
          </div>
        </Card>

        <Card className="p-6">
          <h2 className="mb-4 font-semibold text-stone-800">{orderId ? 'Quantities to dispatch' : 'Products to dispatch'}</h2>

          {orderId && (
            orderLines.length === 0 ? (
              <p className="text-sm text-stone-500">Everything on this order has already been dispatched.</p>
            ) : (
              <div className="space-y-3">
                {orderLines.map((l, i) => (
                  <div key={l.order_item} className="grid items-end gap-3 md:grid-cols-[2fr_1fr_1fr]">
                    <Field label={i === 0 ? 'Product' : undefined}><div className="py-2 text-sm text-stone-800">{l.label}</div></Field>
                    <Field label={i === 0 ? `Still to ship (${l.unit})` : undefined}><div className="py-2 text-sm tabular-nums text-stone-600">{l.remaining}</div></Field>
                    <Field label={i === 0 ? 'Dispatch now' : undefined}>
                      <Input inputMode="decimal" placeholder="0" value={l.quantity} onChange={(e) => setOrderLines(orderLines.map((x) => x.order_item === l.order_item ? { ...x, quantity: e.target.value } : x))} />
                    </Field>
                  </div>
                ))}
              </div>
            )
          )}

          {!orderId && (
            <div className="space-y-3">
              {direct.map((l, i) => (
                <div key={l.key} className="grid items-end gap-3 md:grid-cols-[2fr_2fr_1fr_auto]">
                  <Field label={i === 0 ? 'Product' : undefined}>
                    <Select value={l.product} onChange={(e) => setDirect(direct.map((x) => x.key === l.key ? { ...x, product: e.target.value, batch: '' } : x))}>
                      <option value="">Select product</option>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
                    </Select>
                  </Field>
                  <Field label={i === 0 ? 'Batch' : undefined} hint={i === 0 ? 'Automatic = earliest expiry first' : undefined}>
                    <Select value={l.batch} onChange={(e) => setDirect(direct.map((x) => x.key === l.key ? { ...x, batch: e.target.value } : x))} disabled={!l.product}>
                      <option value="">Automatic (earliest expiry first)</option>
                      {batchOptions(l.product).map((b) => (
                        <option key={b.id} value={b.batch}>{b.batch_number} · expires {formatDate(b.expiry_date)} · {Number(b.available_qty)} free</option>
                      ))}
                    </Select>
                  </Field>
                  <Field label={i === 0 ? 'Quantity' : undefined}>
                    <Input inputMode="decimal" value={l.quantity} onChange={(e) => setDirect(direct.map((x) => x.key === l.key ? { ...x, quantity: e.target.value } : x))} />
                  </Field>
                  <Button type="button" variant="ghost" onClick={() => setDirect(direct.filter((x) => x.key !== l.key))} disabled={direct.length === 1} aria-label="Remove line">
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              ))}
              <Button type="button" variant="outline" onClick={() => setDirect([...direct, { key: Date.now(), product: '', batch: '', quantity: '' }])}>
                <Plus className="h-4 w-4" /> Add product
              </Button>
            </div>
          )}
        </Card>

        <div className="flex justify-end">
          <Button type="submit" disabled={busy}>{busy ? 'Creating…' : 'Create dispatch'}</Button>
        </div>
      </form>
    </>
  )
}
