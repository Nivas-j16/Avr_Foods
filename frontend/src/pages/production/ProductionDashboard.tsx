import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Paginated } from '../../types'
import { BATCH_STATUS_LABEL, BATCH_STATUS_TONE, type ProductionBatch, type BatchStatus } from '../../types-phase3'

interface Summary {
  today_completed_batches: number
  today_output_qty: string
  planned_batches_today: number
  in_progress: number
  in_quality_check: number
  pending_plans: number
}

export function ProductionDashboard() {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [batches, setBatches] = useState<Paginated<ProductionBatch> | null>(null)
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Summary>('/production/summary/').then((r) => setSummary(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [])

  useEffect(() => {
    api.get<Paginated<ProductionBatch>>('/production/batches/', { params: { status: status || undefined, page } })
      .then((r) => setBatches(r.data))
      .catch((e) => setError(apiErrorMessage(e, 'Could not load batches.')))
  }, [status, page])

  return (
    <>
      <PageHeader
        title="Production"
        description="Batches, plans and quality checks for idli and dosa batter."
        actions={
          <>
            <Link to="/production/recipes"><Button variant="outline">Recipes</Button></Link>
            <Link to="/production/plans"><Button variant="outline">Plans</Button></Link>
            <Link to="/production/batches/new"><Button><Plus className="h-4 w-4" /> New batch</Button></Link>
          </>
        }
      />
      {error && <div className="mb-4"><ErrorBox message={error} /></div>}

      {summary && (
        <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Output today" value={`${Number(summary.today_output_qty)} units`} sub={`${summary.today_completed_batches} batch(es) completed`} />
          <Stat label="Batches in progress" value={String(summary.in_progress)} />
          <Stat label="Awaiting quality check" value={String(summary.in_quality_check)} />
          <Stat label="Open production plans" value={String(summary.pending_plans)} />
        </div>
      )}

      <Card>
        <div className="flex flex-col gap-3 border-b border-stone-200 p-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="font-semibold text-stone-800">Batches</h2>
          <Select className="sm:w-56" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {Object.entries(BATCH_STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
        {!batches && !error && <Spinner />}
        {batches && batches.results.length === 0 && <EmptyState message="No batches yet." />}
        {batches && batches.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Batch</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Made on</th>
                  <th className="px-4 py-3">Expiry</th>
                  <th className="px-4 py-3 text-right">Planned</th>
                  <th className="px-4 py-3 text-right">Actual</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {batches.results.map((b) => (
                  <tr key={b.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/production/batches/${b.id}`} className="text-maroon hover:underline">{b.batch_number}</Link>
                    </td>
                    <td className="px-4 py-3">{b.product_name}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(b.manufacturing_date)}</td>
                    <td className="px-4 py-3 text-stone-600">{formatDate(b.expiry_date)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{Number(b.planned_qty)} {b.unit}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{Number(b.actual_qty) ? `${Number(b.actual_qty)} ${b.unit}` : '—'}</td>
                    <td className="px-4 py-3"><Badge tone={BATCH_STATUS_TONE[b.status as BatchStatus]}>{BATCH_STATUS_LABEL[b.status]}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {batches && <Pagination page={page} count={batches.count} onChange={setPage} />}
      </Card>
    </>
  )
}

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <Card className="p-5">
      <div className="text-sm text-stone-500">{label}</div>
      <div className="mt-2 text-2xl font-semibold text-maroon">{value}</div>
      {sub && <div className="mt-1 text-xs text-stone-500">{sub}</div>}
    </Card>
  )
}
