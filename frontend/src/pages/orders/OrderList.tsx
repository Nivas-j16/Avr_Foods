import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatMoney } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, Select, Spinner, Input } from '../../components/ui'
import type { Paginated, SalesOrder } from '../../types'
import { ORDER_STATUS_LABEL, ORDER_STATUS_TONE } from './orderStatus'

export function OrderList() {
  const [data, setData] = useState<Paginated<SalesOrder> | null>(null)
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [debounced, setDebounced] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => { setDebounced(search); setPage(1) }, 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cancelled = false
    api
      .get<Paginated<SalesOrder>>('/orders/', {
        params: {
          search: debounced || undefined,
          status: status || undefined,
          order_date_from: from || undefined,
          order_date_to: to || undefined,
          page,
        },
      })
      .then((r) => !cancelled && (setData(r.data), setError(null)))
      .catch((e) => !cancelled && setError(apiErrorMessage(e, 'Could not load orders.')))
    return () => { cancelled = true }
  }, [debounced, status, from, to, page])

  return (
    <>
      <PageHeader
        title="Customer orders"
        description="Bulk orders from supermarkets, distributors, hotels and other customers."
        actions={<Link to="/orders/new"><Button><Plus className="h-4 w-4" /> New order</Button></Link>}
      />
      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-5">
          <Input className="md:col-span-2" placeholder="Search order no. or customer" value={search} onChange={(e) => setSearch(e.target.value)} />
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {Object.entries(ORDER_STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
          <Input type="date" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1) }} aria-label="From date" />
          <Input type="date" value={to} onChange={(e) => { setTo(e.target.value); setPage(1) }} aria-label="To date" />
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No orders match these filters." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Order</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Order date</th>
                  <th className="px-4 py-3">Delivery by</th>
                  <th className="px-4 py-3 text-right">Value (before GST)</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((o) => (
                  <tr key={o.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/orders/${o.id}`} className="text-forest hover:underline">{o.order_number ?? `Draft #${o.id}`}</Link>
                    </td>
                    <td className="px-4 py-3 text-stone-800">{o.customer_name}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(o.order_date)}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(o.delivery_date)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(o.taxable_total)}</td>
                    <td className="px-4 py-3"><Badge tone={ORDER_STATUS_TONE[o.status]}>{ORDER_STATUS_LABEL[o.status]}</Badge></td>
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
