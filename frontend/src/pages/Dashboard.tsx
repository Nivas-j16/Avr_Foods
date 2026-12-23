import { useEffect, useState, type ComponentType } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Boxes,
  CalendarCheck,
  Factory,
  FileText,
  HandCoins,
  Package,
  PackageOpen,
  ShoppingBag,
  ShoppingCart,
  TrendingUp,
  Truck,
  Users,
  Wallet,
} from 'lucide-react'
import { api, apiErrorMessage } from '../lib/api'
import { Card, ErrorBox, Spinner } from '../components/ui'
import { formatMoney } from '../lib/format'
import { cn } from '../lib/utils'
import type { DashboardSummary } from '../types'

type Icon = ComponentType<{ className?: string; strokeWidth?: number }>
type Tone = 'green' | 'maroon'

const circle: Record<Tone, string> = {
  green: 'bg-gradient-to-br from-forest-light to-forest-dark',
  maroon: 'bg-gradient-to-br from-maroon-light to-maroon-dark',
}
const ghost: Record<Tone, string> = { green: 'text-forest/10', maroon: 'text-maroon/10' }

function Stat({ to, label, value, icon: I, tone }: { to: string; label: string; value: number; icon: Icon; tone: Tone }) {
  return (
    <Link to={to} className="group">
      <Card className="relative flex h-full items-center gap-4 overflow-hidden p-5 transition group-hover:-translate-y-0.5 group-hover:shadow-md">
        <span className={cn('flex h-14 w-14 shrink-0 items-center justify-center rounded-full text-white shadow-md', circle[tone])}>
          <I className="h-6 w-6" />
        </span>
        <div className="relative z-10">
          <div className="text-sm text-stone-700">{label}</div>
          <div className="mt-1 text-3xl font-bold text-stone-900">{value}</div>
        </div>
        <I className={cn('pointer-events-none absolute -bottom-3 -right-2 h-20 w-20', ghost[tone])} strokeWidth={1.5} />
        <span aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 h-6 bg-gradient-to-t from-forest-mist/60 to-transparent" />
      </Card>
    </Link>
  )
}

function Money({
  to,
  label,
  value,
  sub,
  icon: I,
  iconClass = 'text-forest',
  valueClass = 'text-stone-900',
}: {
  to: string
  label: string
  value: string
  sub?: string
  icon: Icon
  iconClass?: string
  valueClass?: string
}) {
  return (
    <Link to={to} className="group">
      <Card className="relative flex h-full items-start gap-4 overflow-hidden p-5 transition group-hover:-translate-y-0.5 group-hover:shadow-md">
        <I className={cn('mt-0.5 h-8 w-8 shrink-0', iconClass)} />
        <div className="relative z-10 min-w-0">
          <div className="text-sm text-stone-700">{label}</div>
          <div className={cn('mt-1 truncate text-2xl font-bold', valueClass)}>{formatMoney(value)}</div>
          {sub && <div className="mt-1 text-xs text-stone-600">{sub}</div>}
        </div>
        <I className="pointer-events-none absolute -bottom-3 -right-2 h-16 w-16 text-forest/10" strokeWidth={1.5} />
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
      {/* Brand banner */}
      <div className="relative -mx-4 -mt-6 mb-6 overflow-hidden px-4 pb-2 pt-6 md:-mx-8 md:px-8">
        <img
          src="/dashboard-hero.webp"
          alt=""
          aria-hidden
          className="pointer-events-none absolute right-0 top-0 hidden h-full max-h-56 w-auto max-w-[60%] object-cover object-left md:block"
        />
        <div className="relative flex items-center gap-5 py-2">
          <img src="/avr-logo.png" alt="AVR Foods logo" className="h-24 w-24 shrink-0 drop-shadow md:h-28 md:w-28" />
          <div>
            <h1 className="text-3xl font-bold text-forest-dark md:text-4xl">AVR Foods</h1>
            <p className="mt-1 text-lg font-medium italic text-forest md:text-xl">Pure Taste. Healthy Life.</p>
            <p className="mt-1 text-sm text-stone-600">Dashboard · overview of manufacturing, stock, sales and collections</p>
          </div>
        </div>
      </div>

      {error && <ErrorBox message={error} />}
      {!summary && !error && <Spinner />}
      {summary && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat to="/customers" label="Active customers" value={summary.total_customers} icon={Users} tone="green" />
            <Stat to="/products" label="Active products" value={summary.active_products} icon={Package} tone="maroon" />
            <Stat to="/orders" label="Open customer orders" value={summary.pending_customer_orders} icon={ShoppingCart} tone="green" />
            <Stat to="/purchases" label="Open purchases" value={summary.pending_purchases} icon={ShoppingBag} tone="maroon" />
            <Stat to="/production" label="Open production plans" value={summary.pending_production_plans} icon={Factory} tone="maroon" />
            <Stat to="/dispatch" label="Open dispatches" value={summary.open_dispatches} icon={Truck} tone="green" />
            <Stat
              to="/inventory"
              label="Stock alerts (low or expiring)"
              value={summary.low_stock_items + summary.expiring_batches}
              icon={AlertTriangle}
              tone="maroon"
            />
            <Stat to="/billing" label="Draft invoices" value={summary.pending_invoices} icon={FileText} tone="green" />
          </div>

          <section className="mt-6 rounded-2xl bg-forest-mist/70 p-4">
            <div className="mb-4 flex items-center justify-between px-1">
              <h2 className="flex items-center gap-2 text-base font-bold uppercase tracking-wide text-forest-dark">
                <HandCoins className="h-5 w-5" /> Money
              </h2>
              <Link
                to="/reports"
                className="inline-flex items-center gap-2 rounded-lg bg-forest px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-forest-dark"
              >
                View Reports <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Money
                to="/reports?report=sales-period"
                label="Sales this month"
                value={summary.month_sales}
                sub={`Today ${formatMoney(summary.today_sales)}`}
                icon={Wallet}
              />
              <Money to="/payments/ledger" label="Customers owe us" value={summary.outstanding_total} icon={Users} />
              <Money
                to="/reports?report=sales-outstanding"
                label="Overdue"
                value={summary.overdue_total}
                icon={AlertCircle}
                iconClass="text-red-600"
                valueClass={Number(summary.overdue_total) > 0 ? 'text-red-600' : 'text-stone-900'}
              />
              <Money to="/payments" label="Collected this month" value={summary.collected_this_month} icon={CalendarCheck} />
            </div>
            <div className="mt-4 grid gap-4 md:grid-cols-3">
              <Money
                to="/reports?report=sales-period"
                label="Total sales (issued invoices)"
                value={summary.total_sales}
                sub={`${summary.total_invoices} invoice(s)`}
                icon={TrendingUp}
              />
              <Money
                to="/reports?report=inventory-raw"
                label="Raw material stock value"
                value={summary.raw_material_stock_value}
                icon={PackageOpen}
                iconClass="text-[#8A6D1E]"
              />
              <Money
                to="/reports?report=inventory-finished"
                label="Finished goods value (cost)"
                value={summary.finished_goods_stock_value}
                icon={Boxes}
                iconClass="text-forest-light"
              />
            </div>
          </section>

          <p className="mt-6 text-right text-2xl font-semibold italic text-forest-dark">
            Good Food. <span className="text-maroon">Good Mood.</span>
          </p>
        </>
      )}
    </>
  )
}
