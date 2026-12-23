import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatMoney } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Input, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Paginated, PurchaseOrder } from '../../types'
import { PURCHASE_STATUS_LABEL, PURCHASE_STATUS_TONE } from '../orders/orderStatus'

export function PurchaseList() {
  const [data, setData] = useState<Paginated<PurchaseOrder> | null>(null)
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [debounced, setDebounced] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => { setDebounced(search); setPage(1) }, 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cancelled = false
    api
      .get<Paginated<PurchaseOrder>>('/purchases/', { params: { search: debounced || undefined, status: status || undefined, page } })
      .then((r) => !cancelled && (setData(r.data), setError(null)))
      .catch((e) => !cancelled && setError(apiErrorMessage(e, 'Could not load purchases.')))
    return () => { cancelled = true }
  }, [debounced, status, page])

  return (
    <>
      <PageHeader
        title="Purchases"
        description="Purchase orders for raw materials and packaging."
        actions={<Link to="/purchases/new"><Button><Plus className="h-4 w-4" /> New purchase</Button></Link>}
      />
      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-3">
          <Input className="md:col-span-2" placeholder="Search PO number or supplier" value={search} onChange={(e) => setSearch(e.target.value)} />
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {Object.entries(PURCHASE_STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No purchases found." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">PO</th>
                  <th className="px-4 py-3">Supplier</th>
                  <th className="px-4 py-3">Purchase date</th>
                  <th className="px-4 py-3">Expected</th>
                  <th className="px-4 py-3 text-right">Grand total</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((p) => (
                  <tr key={p.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/purchases/${p.id}`} className="text-maroon hover:underline">{p.po_number ?? `Draft #${p.id}`}</Link>
                    </td>
                    <td className="px-4 py-3 text-stone-800">{p.supplier_name}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(p.purchase_date)}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(p.expected_delivery_date)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(p.grand_total)}</td>
                    <td className="px-4 py-3"><Badge tone={PURCHASE_STATUS_TONE[p.status]}>{PURCHASE_STATUS_LABEL[p.status]}</Badge></td>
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
