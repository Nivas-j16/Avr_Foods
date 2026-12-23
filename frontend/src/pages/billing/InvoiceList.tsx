import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatMoney } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Input, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Paginated } from '../../types'
import { INVOICE_STATUS_LABEL, paymentLabel, type Invoice, type InvoiceStatus } from '../../types-phase5'

const STATUS_TONE: Record<InvoiceStatus, 'stone' | 'green' | 'red'> = { DRAFT: 'stone', FINALIZED: 'green', CANCELLED: 'red' }
const PAY_TONE: Record<string, 'stone' | 'amber' | 'green' | 'red' | 'maroon'> = {
  Unpaid: 'amber', 'Partially Paid': 'maroon', Paid: 'green', 'Not issued': 'stone', Cancelled: 'red', Overdue: 'red',
}

export function InvoiceList() {
  const [data, setData] = useState<Paginated<Invoice> | null>(null)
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
    api.get<Paginated<Invoice>>('/billing/invoices/', {
      params: { search: debounced || undefined, status: status || undefined, date_from: from || undefined, date_to: to || undefined, page },
    })
      .then((r) => !cancelled && (setData(r.data), setError(null)))
      .catch((e) => !cancelled && setError(apiErrorMessage(e, 'Could not load invoices.')))
    return () => { cancelled = true }
  }, [debounced, status, from, to, page])

  return (
    <>
      <PageHeader
        title="Invoices"
        description="GST tax invoices. Finalized invoices are permanent records."
        actions={<Link to="/billing/new"><Button><Plus className="h-4 w-4" /> New invoice</Button></Link>}
      />
      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-5">
          <Input className="md:col-span-2" placeholder="Search invoice no., customer or order" value={search} onChange={(e) => setSearch(e.target.value)} />
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            {Object.entries(INVOICE_STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
          <Input type="date" aria-label="From date" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1) }} />
          <Input type="date" aria-label="To date" value={to} onChange={(e) => { setTo(e.target.value); setPage(1) }} />
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No invoices match these filters." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Invoice no.</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Due</th>
                  <th className="px-4 py-3 text-right">Grand total</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Payment</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((inv) => {
                  const pay = paymentLabel(inv)
                  return (
                    <tr key={inv.id} className="hover:bg-cream/60">
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                        <Link to={`/billing/${inv.id}`} className="text-maroon hover:underline">{inv.invoice_number ?? `Draft #${inv.id}`}</Link>
                      </td>
                      <td className="px-4 py-3 text-stone-800">{inv.customer_name}</td>
                      <td className="px-4 py-3 text-stone-600">{formatDate(inv.invoice_date)}</td>
                      <td className="px-4 py-3 text-stone-600">{formatDate(inv.due_date)}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{formatMoney(inv.grand_total)}</td>
                      <td className="px-4 py-3"><Badge tone={STATUS_TONE[inv.status]}>{INVOICE_STATUS_LABEL[inv.status]}</Badge></td>
                      <td className="px-4 py-3"><Badge tone={PAY_TONE[pay] ?? 'stone'}>{pay}</Badge></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pagination page={page} count={data.count} onChange={setPage} />}
      </Card>
    </>
  )
}
