import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Download, FileSpreadsheet, FileText, Printer } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { downloadFile } from '../../lib/files'
import { formatDate, formatMoney } from '../../lib/format'
import { Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { cn } from '../../lib/utils'
import { useToast } from '../../store/toast'
import type { Customer, Paginated, Product, Supplier } from '../../types'
import type { CatalogGroup, ReportResult } from '../../types-phase6'

const today = () => new Date().toISOString().slice(0, 10)
const monthStart = () => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10) }

function formatCell(value: string | number | null, kind: string): string {
  if (value === null || value === '') return '—'
  if (kind === 'money') return formatMoney(String(value))
  if (kind === 'date') return formatDate(String(value))
  if (kind === 'percent') return `${Number(value).toFixed(2)}%`
  if (kind === 'number') return Number(value).toLocaleString('en-IN', { maximumFractionDigits: 3 })
  return String(value)
}

export function ReportsPage() {
  const push = useToast((s) => s.push)
  const [params, setParams] = useSearchParams()
  const [catalog, setCatalog] = useState<CatalogGroup[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [key, setKey] = useState(params.get('report') ?? 'sales-period')
  const [from, setFrom] = useState(monthStart())
  const [to, setTo] = useState(today())
  const [group, setGroup] = useState('month')
  const [days, setDays] = useState('30')
  const [customer, setCustomer] = useState(params.get('customer') ?? '')
  const [supplier, setSupplier] = useState('')
  const [product, setProduct] = useState('')
  const [result, setResult] = useState<ReportResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get<CatalogGroup[]>('/reports/catalog/').then((r) => setCatalog(r.data)).catch((e) => setError(apiErrorMessage(e)))
    api.get<Paginated<Customer>>('/customers/', { params: { page_size: 200 } }).then((r) => setCustomers(r.data.results)).catch(() => {})
    api.get<Paginated<Supplier>>('/suppliers/', { params: { page_size: 200 } }).then((r) => setSuppliers(r.data.results)).catch(() => {})
    api.get<Paginated<Product>>('/products/', { params: { page_size: 200 } }).then((r) => setProducts(r.data.results)).catch(() => {})
  }, [])

  const current = useMemo(() => catalog.flatMap((g) => g.reports).find((r) => r.key === key), [catalog, key])
  const uses = (p: string) => current?.params.includes(p) ?? false

  function queryString(extra: Record<string, string> = {}) {
    const q = new URLSearchParams({ date_from: from, date_to: to, group, days, ...extra })
    if (customer && uses('customer')) q.set('customer', customer)
    if (supplier && uses('supplier')) q.set('supplier', supplier)
    if (product && uses('product')) q.set('product', product)
    return q.toString()
  }

  function select(nextKey: string) {
    setKey(nextKey)
    setResult(null)
    setParams({ report: nextKey })
  }

  async function run() {
    if (!key) return
    setLoading(true)
    setError(null)
    try {
      const { data } = await api.get<ReportResult>(`/reports/${key}/?${queryString()}`)
      setResult(data)
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not run the report.'))
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (catalog.length && key) run()
    // run once the catalogue is loaded, and whenever the chosen report changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, catalog.length])

  async function exportAs(kind: 'xlsx' | 'pdf') {
    try {
      await downloadFile(`/reports/${key}/?${queryString({ export: kind })}`, `${key}_${from}_${to}.${kind}`)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  return (
    <>
      <PageHeader title="Reports" description="Sales, production, inventory, purchases and finance. Export to Excel or PDF, or print." />
      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <Card className="h-fit p-3 print:hidden">
          {catalog.map((g) => (
            <div key={g.key} className="mb-3">
              <div className="px-2 pb-1 text-xs font-semibold uppercase tracking-wide text-stone-500">{g.label}</div>
              <ul className="space-y-0.5">
                {g.reports.map((r) => (
                  <li key={r.key}>
                    <button
                      onClick={() => select(r.key)}
                      className={cn('w-full rounded-md px-2 py-1.5 text-left text-sm', key === r.key ? 'bg-maroon text-cream' : 'text-stone-700 hover:bg-cream')}
                    >
                      {r.label}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </Card>

        <div className="space-y-4">
          <Card className="grid gap-4 p-4 print:hidden md:grid-cols-4">
            {uses('date_range') && (
              <>
                <Field label="From"><Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
                <Field label="To"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
              </>
            )}
            {uses('group') && (
              <Field label="Group by">
                <Select value={group} onChange={(e) => setGroup(e.target.value)}>
                  <option value="day">Day</option><option value="week">Week</option><option value="month">Month</option>
                </Select>
              </Field>
            )}
            {uses('days') && <Field label="Expiring within (days)"><Input inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value)} /></Field>}
            {uses('customer') && (
              <Field label="Customer">
                <Select value={customer} onChange={(e) => setCustomer(e.target.value)}>
                  <option value="">All customers</option>
                  {customers.map((c) => <option key={c.id} value={c.id}>{c.company_name}</option>)}
                </Select>
              </Field>
            )}
            {uses('supplier') && (
              <Field label="Supplier">
                <Select value={supplier} onChange={(e) => setSupplier(e.target.value)}>
                  <option value="">All suppliers</option>
                  {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </Select>
              </Field>
            )}
            {uses('product') && (
              <Field label="Product">
                <Select value={product} onChange={(e) => setProduct(e.target.value)}>
                  <option value="">All products</option>
                  {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </Select>
              </Field>
            )}
            <div className="flex items-end gap-2 md:col-span-4">
              <Button onClick={run} disabled={loading}>{loading ? 'Running…' : 'Run report'}</Button>
              <Button variant="outline" onClick={() => exportAs('xlsx')} disabled={!result}><FileSpreadsheet className="h-4 w-4" /> Excel</Button>
              <Button variant="outline" onClick={() => exportAs('pdf')} disabled={!result}><FileText className="h-4 w-4" /> PDF</Button>
              <Button variant="outline" onClick={() => window.print()} disabled={!result}><Printer className="h-4 w-4" /> Print</Button>
            </div>
          </Card>

          {error && <ErrorBox message={error} />}
          {loading && !result && <Spinner />}

          {result && (
            <Card className="p-5 print:border-0 print:shadow-none">
              <div className="mb-1 text-lg font-semibold text-maroon">{result.title}</div>
              <div className="mb-4 text-xs text-stone-500">{result.filters}</div>
              {result.rows.length === 0 ? <EmptyState message="Nothing to show for these filters." /> : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-stone-200 text-sm">
                    <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                      <tr>
                        {result.columns.map((c) => (
                          <th key={c.key} className={cn('px-3 py-2', ['money', 'number', 'percent'].includes(c.kind) && 'text-right')}>{c.label}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-stone-100 bg-white">
                      {result.rows.map((row, i) => (
                        <tr key={i}>
                          {result.columns.map((c) => (
                            <td key={c.key} className={cn('px-3 py-2', ['money', 'number', 'percent'].includes(c.kind) && 'text-right tabular-nums')}>
                              {formatCell(row[c.key], c.kind)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                    {Object.keys(result.totals).length > 0 && (
                      <tfoot className="bg-cream/60">
                        <tr>
                          {result.columns.map((c, idx) => (
                            <td key={c.key} className={cn('px-3 py-2 font-semibold', ['money', 'number', 'percent'].includes(c.kind) && 'text-right tabular-nums')}>
                              {idx === 0 ? 'Total' : result.totals[c.key] !== undefined ? formatCell(result.totals[c.key], c.kind) : ''}
                            </td>
                          ))}
                        </tr>
                      </tfoot>
                    )}
                  </table>
                </div>
              )}
              <div className="mt-4 hidden text-xs text-stone-500 print:block">Printed {new Date().toLocaleString('en-IN')}</div>
            </Card>
          )}
          {!result && !loading && !error && (
            <Card className="flex items-center gap-3 p-5 text-sm text-stone-500 print:hidden"><Download className="h-4 w-4" /> Choose a report and run it.</Card>
          )}
        </div>
      </div>
    </>
  )
}
