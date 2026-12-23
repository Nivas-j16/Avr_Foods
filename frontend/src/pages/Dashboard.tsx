import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, apiErrorMessage } from '../lib/api'
import { Card, ErrorBox, Spinner } from '../components/ui'
import { formatMoney } from '../lib/format'
import type { DashboardSummary } from '../types'

function Stat({ to, label, value }: { to: string; label: string; value: number }) {
  return (
    <Link to={to}>
      <Card className="p-5 transition hover:border-maroon/40">
        <div className="text-sm text-stone-500">{label}</div>
        <div className="mt-2 text-3xl font-semibold text-maroon">{value}</div>
      </Card>
    </Link>
  )
}

function Money({ to, label, value, sub, tone }: { to: string; label: string; value: string; sub?: string; tone?: 'red' }) {
  return (
    <Link to={to}>
      <Card className="p-5 transition hover:border-maroon/40">
        <div className="text-sm text-stone-500">{label}</div>
        <div className={`mt-2 text-2xl font-semibold ${tone === 'red' ? 'text-red-600' : 'text-maroon'}`}>{formatMoney(value)}</div>
        {sub && <div className="mt-1 text-xs text-stone-500">{sub}</div>}
      </Card>
    </Link>
  )
}

export function Dashboard() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .get<DashboardSummary>('/dashboard/summary/')
      .then((r) => setSummary(r.data))
      .catch((e) => setError(apiErrorMessage(e, 'Could not load dashboard.')))
  }, [])

  return (
    <>
      <div className="mb-6 flex items-center gap-4">
        <img src="/avr-logo.png" alt="AVR Foods logo" className="h-16 w-16" />
        <div>
          <h1 className="text-2xl font-semibold text-maroon">AVR Foods</h1>
          <p className="text-sm text-stone-500">Dashboard · overview of manufacturing, stock, sales and collections</p>
        </div>
      </div>
      {error && <ErrorBox message={error} />}
      {!summary && !error && <Spinner />}
      {summary && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat to="/customers" label="Active customers" value={summary.total_customers} />
            <Stat to="/products" label="Active products" value={summary.active_products} />
            <Stat to="/orders" label="Open customer orders" value={summary.pending_customer_orders} />
            <Stat to="/purchases" label="Open purchases" value={summary.pending_purchases} />
            <Stat to="/production" label="Open production plans" value={summary.pending_production_plans} />
            <Stat to="/dispatch" label="Open dispatches" value={summary.open_dispatches} />
            <Stat to="/inventory" label="Stock alerts (low or expiring)" value={summary.low_stock_items + summary.expiring_batches} />
            <Stat to="/billing" label="Draft invoices" value={summary.pending_invoices} />
          </div>

          <h2 className="mb-3 mt-8 text-sm font-semibold uppercase tracking-wide text-stone-500">Money</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Money to="/reports?report=sales-period" label="Sales this month" value={summary.month_sales} sub={`Today ${formatMoney(summary.today_sales)}`} />
            <Money to="/payments/ledger" label="Customers owe us" value={summary.outstanding_total} />
            <Money to="/reports?report=sales-outstanding" label="Overdue" value={summary.overdue_total} tone="red" />
            <Money to="/payments" label="Collected this month" value={summary.collected_this_month} />
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Money to="/reports?report=sales-period" label="Total sales (issued invoices)" value={summary.total_sales} sub={`${summary.total_invoices} invoice(s)`} />
            <Money to="/reports?report=inventory-raw" label="Raw material stock value" value={summary.raw_material_stock_value} />
            <Money to="/reports?report=inventory-finished" label="Finished goods value (cost)" value={summary.finished_goods_stock_value} />
          </div>
        </>
      )}
    </>
  )
}
