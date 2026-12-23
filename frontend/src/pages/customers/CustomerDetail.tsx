import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { CUSTOMER_TYPE_LABELS, formatMoney } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, Input, PageHeader, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Customer, CustomerPrice, Paginated, Product } from '../../types'

export function CustomerDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [customer, setCustomer] = useState<Customer | null>(null)
  const [products, setProducts] = useState<Product[]>([])
  const [prices, setPrices] = useState<Record<number, string>>({})
  const [savingPrices, setSavingPrices] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Customer>(`/customers/${id}/`).then((r) => setCustomer(r.data)).catch((e) => setError(apiErrorMessage(e)))
    api.get<CustomerPrice[]>(`/customers/${id}/price-list/`).then((r) => {
      const map: Record<number, string> = {}
      r.data.forEach((p) => (map[p.product] = p.price))
      setPrices(map)
    }).catch(() => {})
    api
      .get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } })
      .then((r) => setProducts(r.data.results))
      .catch(() => {})
  }, [id])

  const configuredCount = useMemo(() => Object.values(prices).filter((v) => v !== '').length, [prices])

  async function savePrices() {
    const payload = Object.entries(prices)
      .filter(([, v]) => v.trim() !== '')
      .map(([product, price]) => ({ product: Number(product), price }))
    setSavingPrices(true)
    try {
      await api.put(`/customers/${id}/price-list/`, payload)
      push('Customer price list saved.')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setSavingPrices(false)
    }
  }

  async function toggleActive() {
    if (!customer) return
    const action = customer.is_active ? 'deactivate' : 'activate'
    if (!window.confirm(`Are you sure you want to ${action} ${customer.company_name}?`)) return
    try {
      const { data } = await api.post<Customer>(`/customers/${customer.id}/${action}/`)
      setCustomer({ ...customer, is_active: data.is_active })
      push(`Customer ${action}d.`)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!customer) return <Spinner />

  return (
    <>
      <PageHeader
        title={customer.company_name}
        description={`${customer.customer_code} · ${CUSTOMER_TYPE_LABELS[customer.customer_type]}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/customers')}>Back</Button>
            <Link to={`/customers/${customer.id}/edit`}><Button>Edit</Button></Link>
            <Button variant={customer.is_active ? 'danger' : 'primary'} onClick={toggleActive}>
              {customer.is_active ? 'Deactivate' : 'Activate'}
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-stone-500">Company & billing</h2>
          <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
            <Item label="Status"><Badge tone={customer.is_active ? 'green' : 'stone'}>{customer.is_active ? 'Active' : 'Inactive'}</Badge></Item>
            <Item label="GSTIN"><span className="font-mono">{customer.gstin || 'Unregistered'}</span></Item>
            <Item label="Contact person">{customer.contact_person || '—'}</Item>
            <Item label="Mobile">{customer.mobile || '—'}</Item>
            <Item label="Email">{customer.email || '—'}</Item>
            <Item label="State / PIN">{customer.state} · {customer.pin_code}</Item>
            <Item label="Billing address"><span className="whitespace-pre-line">{customer.billing_address}</span></Item>
            <Item label="Credit limit">{formatMoney(customer.credit_limit)}</Item>
            <Item label="Payment terms">{customer.payment_terms_days ? `${customer.payment_terms_days} days` : 'On delivery'}</Item>
          </dl>
        </Card>

        <Card className="p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-stone-500">Delivery addresses</h2>
          {customer.addresses.length === 0 && <p className="text-sm text-stone-500">None added.</p>}
          <ul className="space-y-3 text-sm">
            {customer.addresses.map((a) => (
              <li key={a.id ?? a.label} className="rounded-md bg-cream/60 p-3">
                <div className="flex items-center justify-between">
                  <span className="font-medium">{a.label}</span>
                  {a.is_default_delivery && <Badge tone="maroon">Default</Badge>}
                </div>
                <div className="mt-1 whitespace-pre-line text-stone-600">{a.address}</div>
                <div className="text-stone-500">{a.state} · {a.pin_code}</div>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-6">
        <div className="flex flex-col gap-2 border-b border-stone-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-semibold text-stone-800">Customer-specific prices</h2>
            <p className="text-xs text-stone-500">
              Leave a product blank to use its standard selling price. {configuredCount} product(s) configured.
            </p>
          </div>
          <Button onClick={savePrices} disabled={savingPrices}>
            {savingPrices ? 'Saving…' : 'Save price list'}
          </Button>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-stone-200 text-sm">
            <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3 text-right">Standard price</th>
                <th className="px-4 py-3 text-right">Customer price (₹)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {products.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-2">
                    <div className="font-medium text-stone-800">{p.name}</div>
                    <div className="font-mono text-xs text-stone-500">{p.sku}</div>
                  </td>
                  <td className="px-4 py-2 text-right tabular-nums text-stone-600">{formatMoney(p.standard_selling_price)}</td>
                  <td className="px-4 py-2 text-right">
                    <Input
                      inputMode="decimal"
                      className="ml-auto h-9 w-36 text-right"
                      placeholder="Standard"
                      value={prices[p.id] ?? ''}
                      onChange={(e) => setPrices({ ...prices, [p.id]: e.target.value })}
                    />
                  </td>
                </tr>
              ))}
              {products.length === 0 && (
                <tr><td colSpan={3} className="px-4 py-6 text-center text-stone-500">No active products.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  )
}

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-stone-500">{label}</dt>
      <dd className="mt-1 text-sm text-stone-800">{children}</dd>
    </div>
  )
}
