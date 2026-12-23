import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDateTime, formatMoney, UNIT_LABELS } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, PageHeader, Pagination, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated, PriceHistoryEntry, Product } from '../../types'

export function ProductDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [product, setProduct] = useState<Product | null>(null)
  const [history, setHistory] = useState<Paginated<PriceHistoryEntry> | null>(null)
  const [historyPage, setHistoryPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    api.get<Product>(`/products/${id}/`).then((r) => setProduct(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    api
      .get<Paginated<PriceHistoryEntry>>(`/products/${id}/price_history/`, { params: { page: historyPage } })
      .then((r) => setHistory(r.data))
      .catch(() => {})
  }, [id, historyPage])

  async function toggleActive() {
    if (!product) return
    const action = product.is_active ? 'deactivate' : 'activate'
    if (!window.confirm(`Are you sure you want to ${action} ${product.name}?`)) return
    try {
      const { data } = await api.post<Product>(`/products/${product.id}/${action}/`)
      setProduct(data)
      push(`Product ${action}d.`)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!product) return <Spinner />

  return (
    <>
      <PageHeader
        title={product.name}
        description={`${product.sku} · ${product.category_name}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/products')}>Back</Button>
            <Link to={`/products/${product.id}/edit`}><Button>Edit</Button></Link>
            <Button variant={product.is_active ? 'danger' : 'primary'} onClick={toggleActive}>
              {product.is_active ? 'Deactivate' : 'Activate'}
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-stone-500">Product details</h2>
          <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
            <Item label="Status"><Badge tone={product.is_active ? 'green' : 'stone'}>{product.is_active ? 'Active' : 'Inactive'}</Badge></Item>
            <Item label="Unit">{UNIT_LABELS[product.unit] ?? product.unit}</Item>
            <Item label="Standard purchase cost">{formatMoney(product.standard_purchase_cost)}</Item>
            <Item label="Standard selling price">{formatMoney(product.standard_selling_price)}</Item>
            <Item label="GST">{Number(product.gst_percent)}%</Item>
            <Item label="Minimum stock level">{Number(product.minimum_stock_level)} {product.unit}</Item>
            <Item label="Shelf life">{product.shelf_life_days ? `${product.shelf_life_days} days` : '—'}</Item>
            <Item label="Description">{product.description || '—'}</Item>
            <Item label="Storage instructions">{product.storage_instructions || '—'}</Item>
          </dl>
        </Card>

        <Card className="p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-stone-500">Alternative units</h2>
          {product.units.length === 0 && <p className="text-sm text-stone-500">No additional units configured.</p>}
          <ul className="space-y-2 text-sm">
            {product.units.map((u) => (
              <li key={u.unit} className="flex justify-between rounded-md bg-cream/60 px-3 py-2">
                <span>
                  {UNIT_LABELS[u.unit] ?? u.unit}
                  {u.is_default && <span className="ml-2 text-xs text-forest">default</span>}
                </span>
                <span className="tabular-nums text-stone-600">1 = {Number(u.conversion_to_base)} {product.unit}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-6">
        <div className="border-b border-stone-200 px-5 py-4">
          <h2 className="font-semibold text-stone-800">Price history</h2>
          <p className="text-xs text-stone-500">Recorded automatically whenever cost, selling price or GST changes.</p>
        </div>
        {!history && <Spinner />}
        {history && history.results.length === 0 && <p className="p-5 text-sm text-stone-500">No price changes yet.</p>}
        {history && history.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Effective from</th>
                  <th className="px-4 py-3 text-right">Purchase cost</th>
                  <th className="px-4 py-3 text-right">Selling price</th>
                  <th className="px-4 py-3 text-right">GST</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {history.results.map((h) => (
                  <tr key={h.id}>
                    <td className="px-4 py-3">{formatDateTime(h.effective_from)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(h.standard_purchase_cost)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(h.standard_selling_price)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{Number(h.gst_percent)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {history && <Pagination page={historyPage} count={history.count} onChange={setHistoryPage} />}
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
