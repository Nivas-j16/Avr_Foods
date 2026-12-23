import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { Plus } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate, formatMoney } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Pagination, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Customer, Paginated } from '../../types'
import type { Invoice } from '../../types-phase5'
import { PAYMENT_METHOD_LABEL, type Payment, type PaymentMethod } from '../../types-phase6'

export function PaymentList() {
  const [data, setData] = useState<Paginated<Payment> | null>(null)
  const [method, setMethod] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<Payment>>('/payments/customer-payments/', { params: { payment_method: method || undefined, page } })
      .then((r) => { setData(r.data); setError(null) })
      .catch((e) => setError(apiErrorMessage(e, 'Could not load payments.')))
  }, [method, page])

  return (
    <>
      <PageHeader
        title="Payments received"
        description="Payments received outside the software, recorded here by the accounts team. No online payments are taken."
        actions={
          <>
            <Link to="/payments/ledger"><Button variant="outline">Customer ledger</Button></Link>
            <Link to="/payments/suppliers"><Button variant="outline">Supplier payments</Button></Link>
            <Link to="/payments/new"><Button><Plus className="h-4 w-4" /> Record payment</Button></Link>
          </>
        }
      />
      <Card>
        <div className="border-b border-stone-200 p-4">
          <Select className="md:w-72" value={method} onChange={(e) => { setMethod(e.target.value); setPage(1) }}>
            <option value="">All methods</option>
            {Object.entries(PAYMENT_METHOD_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No payments recorded yet." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Receipt</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Method</th>
                  <th className="px-4 py-3">Reference</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3 text-right">Unallocated</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((p) => (
                  <tr key={p.id} className={`hover:bg-cream/60 ${p.is_void ? 'text-stone-400' : ''}`}>
                    <td className="px-4 py-3 font-mono text-xs"><Link to={`/payments/${p.id}`} className="text-maroon hover:underline">{p.payment_number}</Link></td>
                    <td className="px-4 py-3">{p.customer_name}</td>
                    <td className="px-4 py-3">{formatDate(p.payment_date)}</td>
                    <td className="px-4 py-3">{PAYMENT_METHOD_LABEL[p.payment_method]}</td>
                    <td className="px-4 py-3 font-mono text-xs">{p.reference_number || '—'}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(p.payment_amount)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(p.unallocated)}</td>
                    <td className="px-4 py-3">{p.is_void ? <Badge tone="red">Voided</Badge> : <Badge tone="green">Recorded</Badge>}</td>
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

interface PaymentFormValues {
  customer: string
  payment_date: string
  payment_amount: string
  payment_method: PaymentMethod
  reference_number: string
  notes: string
}

export function RecordPayment() {
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [customers, setCustomers] = useState<Customer[]>([])
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [allocations, setAllocations] = useState<Record<number, string>>({})
  const [serverError, setServerError] = useState<string | null>(null)
  const { register, handleSubmit, watch, formState: { isSubmitting } } = useForm<PaymentFormValues>({
    defaultValues: { customer: '', payment_date: new Date().toISOString().slice(0, 10), payment_amount: '', payment_method: 'UPI', reference_number: '', notes: '' },
  })
  const customerId = watch('customer')
  const amount = watch('payment_amount')

  useEffect(() => {
    api.get<Paginated<Customer>>('/customers/', { params: { page_size: 200 } }).then((r) => setCustomers(r.data.results)).catch(() => {})
  }, [])

  useEffect(() => {
    setInvoices([])
    setAllocations({})
    if (!customerId) return
    api.get<Paginated<Invoice>>('/billing/invoices/', { params: { customer: customerId, status: 'FINALIZED', page_size: 200 } })
      .then((r) => setInvoices(r.data.results.filter((i) => Number(i.balance_due) > 0).sort((a, b) =>
        (a.due_date ?? a.invoice_date).localeCompare(b.due_date ?? b.invoice_date))))
      .catch((e) => setServerError(apiErrorMessage(e)))
  }, [customerId])

  const allocated = useMemo(() => Object.values(allocations).reduce((s, v) => s + (Number(v) || 0), 0), [allocations])
  const received = Number(amount) || 0
  const unallocated = received - allocated

  function autoFill() {
    let left = received
    const next: Record<number, string> = {}
    for (const inv of invoices) {
      if (left <= 0) break
      const take = Math.min(left, Number(inv.balance_due))
      next[inv.id] = take.toFixed(2)
      left -= take
    }
    setAllocations(next)
  }

  async function onSubmit(v: PaymentFormValues) {
    setServerError(null)
    const lines = Object.entries(allocations).filter(([, a]) => Number(a) > 0).map(([id, a]) => ({ invoice: Number(id), amount: a }))
    if (allocated > received + 0.001) return setServerError('The amounts allocated to invoices are more than the payment received.')
    try {
      const { data } = await api.post('/payments/customer-payments/', {
        customer: Number(v.customer),
        payment_date: v.payment_date,
        payment_amount: v.payment_amount,
        payment_method: v.payment_method,
        reference_number: v.reference_number,
        notes: v.notes,
        allocations: lines,
      })
      push(`Payment ${data.payment_number} recorded.`)
      navigate(`/payments/${data.id}`)
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not record the payment.'))
    }
  }

  return (
    <>
      <PageHeader title="Record customer payment" description="Enter what was received. Allocate it to invoices now, or leave the rest unallocated and allocate later." actions={<Link to="/payments"><Button variant="outline">Cancel</Button></Link>} />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Customer">
            <Select {...register('customer', { required: true })}>
              <option value="">Select customer</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.company_name} ({c.customer_code})</option>)}
            </Select>
          </Field>
          <Field label="Payment date"><Input type="date" {...register('payment_date', { required: true })} /></Field>
          <Field label="Amount received (₹)"><Input inputMode="decimal" {...register('payment_amount', { required: true })} /></Field>
          <Field label="Payment method">
            <Select {...register('payment_method')}>
              {Object.entries(PAYMENT_METHOD_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </Field>
          <Field label="Transaction / reference number"><Input {...register('reference_number')} placeholder="UTR, cheque no., receipt no." /></Field>
          <Field label="Notes"><Input {...register('notes')} /></Field>
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-semibold text-stone-800">Apply to invoices</h2>
              <p className="text-xs text-stone-500">Oldest due first. You can also leave any amount unallocated.</p>
            </div>
            <Button type="button" variant="outline" disabled={!customerId || received <= 0} onClick={autoFill}>Apply oldest first</Button>
          </div>
          {!customerId && <p className="text-sm text-stone-500">Choose a customer to see their open invoices.</p>}
          {customerId && invoices.length === 0 && <p className="text-sm text-stone-500">No open invoices for this customer.</p>}
          {invoices.length > 0 && (
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-2">Invoice</th><th className="px-4 py-2">Due</th><th className="px-4 py-2 text-right">Balance</th><th className="px-4 py-2 text-right">Apply (₹)</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="px-4 py-2 font-mono text-xs">{inv.invoice_number}</td>
                    <td className={`px-4 py-2 ${inv.payment_status === 'OVERDUE' ? 'font-medium text-red-600' : ''}`}>{formatDate(inv.due_date)}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatMoney(inv.balance_due)}</td>
                    <td className="px-4 py-2 text-right">
                      <Input inputMode="decimal" className="ml-auto h-8 w-32 text-right" value={allocations[inv.id] ?? ''} onChange={(e) => setAllocations({ ...allocations, [inv.id]: e.target.value })} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="mt-4 flex flex-col items-end gap-1 border-t border-stone-200 pt-4 text-sm">
            <div className="flex w-80 justify-between"><span>Received</span><span className="tabular-nums">{formatMoney(received)}</span></div>
            <div className="flex w-80 justify-between text-stone-600"><span>Applied to invoices</span><span className="tabular-nums">{formatMoney(allocated)}</span></div>
            <div className={`flex w-80 justify-between font-semibold ${unallocated < -0.001 ? 'text-red-600' : 'text-maroon'}`}>
              <span>Unallocated (advance)</span><span className="tabular-nums">{formatMoney(unallocated)}</span>
            </div>
          </div>
        </Card>

        <div className="flex justify-end">
          <Button type="submit" disabled={isSubmitting || received <= 0}>{isSubmitting ? 'Saving…' : 'Save payment record'}</Button>
        </div>
      </form>
    </>
  )
}

export function PaymentDetail() {
  const { id } = useParams()
  const push = useToast((s) => s.push)
  const navigate = useNavigate()
  const [p, setP] = useState<Payment | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)

  const load = () => api.get<Payment>(`/payments/customer-payments/${id}/`).then((r) => setP(r.data)).catch((e) => setError(apiErrorMessage(e)))
  useEffect(() => { load() }, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  async function run(fn: () => Promise<unknown>, message: string) {
    setBusy(true)
    try {
      await fn()
      push(message)
      await load()
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!p) return <Spinner />
  const unallocated = Number(p.unallocated)

  return (
    <>
      <PageHeader
        title={p.payment_number ?? 'Payment'}
        description={`${p.customer_name} · ${PAYMENT_METHOD_LABEL[p.payment_method]}${p.reference_number ? ` · ref ${p.reference_number}` : ''}`}
        actions={<Button variant="outline" onClick={() => navigate('/payments')}>Back</Button>}
      />
      <div className="mb-6 flex flex-wrap items-center gap-4 text-sm">
        {p.is_void ? <Badge tone="red">Voided</Badge> : <Badge tone="green">Recorded</Badge>}
        <span>Date {formatDate(p.payment_date)}</span>
        <span className="font-semibold">{formatMoney(p.payment_amount)}</span>
        <span className="text-stone-500">Recorded by {p.recorded_by_name ?? '—'}</span>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Applied to invoices</div>
          {p.allocations.length === 0 ? <p className="p-5 text-sm text-stone-500">Nothing applied yet.</p> : (
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <tbody className="divide-y divide-stone-100">
                {p.allocations.map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2"><Link to={`/billing/${a.invoice_id}`} className="font-mono text-xs text-maroon hover:underline">{a.invoice_number}</Link></td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatMoney(a.allocated_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="border-t border-stone-200 px-5 py-3 text-sm">Unallocated: <span className="font-semibold tabular-nums">{formatMoney(p.unallocated)}</span></div>
          {p.notes && <div className="border-t border-stone-200 px-5 py-3 text-sm text-stone-600">{p.notes}</div>}
        </Card>

        <div className="space-y-4">
          {!p.is_void && unallocated > 0 && (
            <Card className="space-y-3 p-5">
              <h2 className="font-semibold text-stone-800">Apply the balance</h2>
              <p className="text-xs text-stone-500">Applies the unallocated amount to the customer's oldest open invoices.</p>
              <Button className="w-full" disabled={busy} onClick={() => run(() => api.post(`/payments/customer-payments/${p.id}/auto-allocate/`), 'Payment applied to open invoices.')}>
                Apply oldest first
              </Button>
            </Card>
          )}
          {!p.is_void && (
            <Card className="space-y-3 p-5">
              <h2 className="font-semibold text-stone-800">Void payment</h2>
              <p className="text-xs text-stone-500">Use for a bounced cheque or a wrong entry. The record stays visible; the invoices go back to outstanding.</p>
              <Field label="Reason"><Textarea value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
              <Button variant="danger" className="w-full" disabled={busy || !reason.trim()} onClick={() => run(() => api.post(`/payments/customer-payments/${p.id}/void/`, { reason }), 'Payment voided.')}>
                Void this payment
              </Button>
            </Card>
          )}
          {p.is_void && <Card className="p-5 text-sm text-red-700">Voided: {p.void_reason}</Card>}
        </div>
      </div>
    </>
  )
}

export function CustomerLedgerPage() {
  const [customers, setCustomers] = useState<Customer[]>([])
  const [customerId, setCustomerId] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [ledger, setLedger] = useState<import('../../types-phase6').CustomerLedger | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<Customer>>('/customers/', { params: { page_size: 200 } }).then((r) => setCustomers(r.data.results)).catch(() => {})
  }, [])

  useEffect(() => {
    if (!customerId) { setLedger(null); return }
    api.get('/payments/customer-ledger/', { params: { customer: customerId, date_from: from || undefined, date_to: to || undefined } })
      .then((r) => { setLedger(r.data); setError(null) })
      .catch((e) => setError(apiErrorMessage(e)))
  }, [customerId, from, to])

  return (
    <>
      <PageHeader title="Customer ledger" description="Statement of account: invoices, payments and the running balance." actions={<Link to="/payments"><Button variant="outline">Back to payments</Button></Link>} />
      <Card className="mb-6 grid gap-4 p-5 md:grid-cols-4">
        <Field label="Customer">
          <Select value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
            <option value="">Select customer</option>
            {customers.map((c) => <option key={c.id} value={c.id}>{c.company_name}</option>)}
          </Select>
        </Field>
        <Field label="From"><Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label="To"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
        <div className="flex items-end gap-2">
          {customerId && <Link to={`/reports?report=finance-ledger&customer=${customerId}`}><Button variant="outline">Open as report</Button></Link>}
        </div>
      </Card>
      {error && <div className="mb-4"><ErrorBox message={error} /></div>}
      {customerId && !ledger && !error && <Spinner />}
      {ledger && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 px-5 py-4">
            <div className="font-semibold text-stone-800">{ledger.customer.name} <span className="font-mono text-xs text-stone-500">{ledger.customer.code}</span></div>
            <div className="text-sm">Outstanding now: <span className="font-semibold text-maroon">{formatMoney(ledger.outstanding)}</span></div>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Date</th><th className="px-4 py-3">Reference</th><th className="px-4 py-3">Description</th><th className="px-4 py-3 text-right">Debit</th><th className="px-4 py-3 text-right">Credit</th><th className="px-4 py-3 text-right">Balance</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                <tr className="bg-cream/50"><td colSpan={5} className="px-4 py-2 text-stone-600">Opening balance</td><td className="px-4 py-2 text-right tabular-nums">{formatMoney(ledger.opening)}</td></tr>
                {ledger.rows.map((r, i) => (
                  <tr key={i}>
                    <td className="px-4 py-2">{formatDate(r.date)}</td>
                    <td className="px-4 py-2 font-mono text-xs">{r.reference}</td>
                    <td className="px-4 py-2">{r.description}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(r.debit) ? formatMoney(r.debit) : ''}</td>
                    <td className="px-4 py-2 text-right tabular-nums text-emerald-700">{Number(r.credit) ? formatMoney(r.credit) : ''}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatMoney(r.balance)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot className="bg-cream/50"><tr><td colSpan={5} className="px-4 py-2 text-right font-medium">Closing balance</td><td className="px-4 py-2 text-right font-semibold tabular-nums">{formatMoney(ledger.closing)}</td></tr></tfoot>
            </table>
          </div>
        </Card>
      )}
    </>
  )
}

export function SupplierPaymentsPage() {
  const push = useToast((s) => s.push)
  const [suppliers, setSuppliers] = useState<{ id: number; name: string; code: string | null }[]>([])
  const [supplierId, setSupplierId] = useState('')
  const [balance, setBalance] = useState<import('../../types-phase6').SupplierLedger | null>(null)
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState<PaymentMethod>('BANK_TRANSFER')
  const [reference, setReference] = useState('')
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10))
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get<Paginated<{ id: number; name: string; code: string | null }>>('/suppliers/', { params: { page_size: 200 } })
      .then((r) => setSuppliers(r.data.results)).catch(() => {})
  }, [])

  function loadBalance(id: string) {
    setSupplierId(id)
    if (!id) { setBalance(null); return }
    api.get('/payments/supplier-balance/', { params: { supplier: id } })
      .then((r) => setBalance(r.data))
      .catch((e) => setError(apiErrorMessage(e)))
  }

  async function pay() {
    setError(null)
    setBusy(true)
    try {
      await api.post('/payments/supplier-payments/', {
        supplier: Number(supplierId), payment_date: date, payment_amount: amount, payment_method: method, reference_number: reference,
      })
      push('Supplier payment recorded.')
      setAmount('')
      setReference('')
      loadBalance(supplierId)
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not record the payment.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="Supplier payments" description="What is owed for goods received, and payments made manually to suppliers." actions={<Link to="/payments"><Button variant="outline">Back to payments</Button></Link>} />
      {error && <div className="mb-4"><ErrorBox message={error} /></div>}
      <Card className="mb-6 p-5">
        <Field label="Supplier">
          <Select value={supplierId} onChange={(e) => loadBalance(e.target.value)}>
            <option value="">Select supplier</option>
            {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.code})</option>)}
          </Select>
        </Field>
      </Card>

      {balance && (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-3">
            <Card className="p-5"><div className="text-sm text-stone-500">Goods received</div><div className="mt-2 text-xl font-semibold">{formatMoney(balance.payable)}</div></Card>
            <Card className="p-5"><div className="text-sm text-stone-500">Paid</div><div className="mt-2 text-xl font-semibold">{formatMoney(balance.paid)}</div></Card>
            <Card className="p-5"><div className="text-sm text-stone-500">Owed to supplier</div><div className="mt-2 text-xl font-semibold text-maroon">{formatMoney(balance.balance)}</div></Card>
          </div>

          <Card className="mb-6 grid gap-4 p-5 md:grid-cols-5">
            <Field label="Date"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
            <Field label="Amount (₹)"><Input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
            <Field label="Method">
              <Select value={method} onChange={(e) => setMethod(e.target.value as PaymentMethod)}>
                {Object.entries(PAYMENT_METHOD_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            </Field>
            <Field label="Reference"><Input value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
            <div className="flex items-end"><Button className="w-full" disabled={busy || !amount} onClick={pay}>Record payment</Button></div>
          </Card>

          <Card>
            <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Ledger</div>
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Date</th><th className="px-4 py-3">Reference</th><th className="px-4 py-3">Description</th><th className="px-4 py-3 text-right">Paid</th><th className="px-4 py-3 text-right">Goods</th><th className="px-4 py-3 text-right">Owed</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {balance.rows.length === 0 && <tr><td colSpan={6} className="px-4 py-6 text-center text-stone-500">No activity yet.</td></tr>}
                {balance.rows.map((r, i) => (
                  <tr key={i}>
                    <td className="px-4 py-2">{formatDate(r.date)}</td>
                    <td className="px-4 py-2 font-mono text-xs">{r.reference}</td>
                    <td className="px-4 py-2">{r.description}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(r.debit) ? formatMoney(r.debit) : ''}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(r.credit) ? formatMoney(r.credit) : ''}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{formatMoney(r.balance)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </>
  )
}
