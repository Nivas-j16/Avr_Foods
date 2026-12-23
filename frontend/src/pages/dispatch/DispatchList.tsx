import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Paginated } from '../../types'
import { DISPATCH_STATUS_LABEL, DISPATCH_STATUS_TONE, type Dispatch, type DispatchStatus } from '../../types-phase4'

export function DispatchList() {
  const [data, setData] = useState<Paginated<Dispatch> | null>(null)
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<Dispatch>>('/dispatch/', { params: { status: status || undefined, page } })
      .then((r) => { setData(r.data); setError(null) })
      .catch((e) => setError(apiErrorMessage(e, 'Could not load dispatches.')))
  }, [status, page])

  return (
    <>
      <PageHeader
        title="Dispatch & delivery"
        description="Send finished goods to customers, track the vehicle, and record delivery."
        actions={<Link to="/dispatch/new"><Button><Plus className="h-4 w-4" /> New dispatch</Button></Link>}
      />
      <Card>
        <div className="border-b border-stone-200 p-4">
          <Select className="md:w-64" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {Object.entries(DISPATCH_STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No dispatches yet." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Dispatch</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Order</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Vehicle</th>
                  <th className="px-4 py-3 text-right">Quantity</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((d) => (
                  <tr key={d.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/dispatch/${d.id}`} className="text-forest hover:underline">{d.dispatch_number}</Link>
                    </td>
                    <td className="px-4 py-3 text-stone-800">{d.customer_name}</td>
                    <td className="px-4 py-3 font-mono text-xs text-stone-600">{d.order_number ?? '—'}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(d.dispatch_date)}</td>
                    <td className="px-4 py-3 text-stone-600">{d.vehicle_number || '—'}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{d.items.reduce((s, i) => s + Number(i.quantity), 0)}</td>
                    <td className="px-4 py-3"><Badge tone={DISPATCH_STATUS_TONE[d.status as DispatchStatus]}>{DISPATCH_STATUS_LABEL[d.status]}</Badge></td>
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
