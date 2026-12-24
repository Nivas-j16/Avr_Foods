import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { fetchFileUrl } from '../../lib/files'
import { formatDate, formatDateTime, formatMoney } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import { INVOICE_STATUS_LABEL, paymentLabel, type Invoice } from '../../types-phase5'

/** Pre-filled email message: a payment request while money is due, a thank-you once paid. */
export function defaultEmailMessage(inv: Pick<Invoice, 'balance_due' | 'due_date'>): string {
  if (Number(inv.balance_due) <= 0) return 'Thank you for your payment. We look forward to serving you again.'
  const by = inv.due_date ? ` on or before ${formatDate(inv.due_date)}` : ''
  return `Thank you for your order. Kindly arrange the payment${by}. Please contact us if you have any questions about this invoice.`
}

export function InvoiceDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [inv, setInv] = useState<Invoice | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [edits, setEdits] = useState<Record<number, { quantity: string; discount: string }>>({})
  const [cancelReason, setCancelReason] = useState('')
  const [emailOpen, setEmailOpen] = useState(false)
  const [emailTo, setEmailTo] = useState('')
  const [emailCc, setEmailCc] = useState('')
  const [emailMessage, setEmailMessage] = useState('')

  const load = useCallback(() => {
    api.get<Invoice>(`/billing/invoices/${id}/`).then((r) => {
      setInv(r.data)
      setEdits(Object.fromEntries(r.data.items.map((i) => [i.id, { quantity: String(Number(i.quantity)), discount: String(Number(i.discount_percent)) }])))
    }).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  useEffect(() => { load() }, [load])

  // Refresh the PDF preview whenever the invoice changes
  useEffect(() => {
    if (!inv) return
    let url: string | null = null
    let cancelled = false
    fetchFileUrl(`/billing/invoices/${inv.id}/pdf/`)
      .then((u) => { if (cancelled) URL.revokeObjectURL(u); else { url = u; setPreviewUrl(u) } })
      .catch(() => {})
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [inv?.id, inv?.status, inv?.grand_total, inv?.items.length]) // eslint-disable-line react-hooks/exhaustive-deps

  async function run(fn: () => Promise<unknown>, message: string) {
    setBusy(true)
    try {
      await fn()
      push(message)
      load()
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  async function saveDraft() {
    if (!inv) return
    await run(
      () => api.patch(`/billing/invoices/${inv.id}/`, {
        lines: inv.items.map((i) => ({
          product: i.product,
          sales_order_item: i.sales_order_item,
          quantity: edits[i.id]?.quantity ?? i.quantity,
          discount_percent: edits[i.id]?.discount ?? i.discount_percent,
        })),
      }),
      'Draft saved.',
    )
  }

  async function openPdf() {
    if (!inv) return
    try {
      const url = await fetchFileUrl(`/billing/invoices/${inv.id}/pdf/`)
      window.open(url, '_blank', 'noopener')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  function openEmail() {
    if (!inv) return
    setEmailTo(inv.customer_email || '')
    setEmailCc('')
    setEmailMessage(defaultEmailMessage(inv))
    setEmailOpen(true)
  }

  const splitAddresses = (s: string) => s.split(/[,;\s]+/).map((a) => a.trim()).filter(Boolean)

  async function sendEmail() {
    if (!inv) return
    const to = splitAddresses(emailTo)
    setBusy(true)
    try {
      const r = await api.post<Invoice>(`/billing/invoices/${inv.id}/email/`, { to, cc: splitAddresses(emailCc), message: emailMessage })
      setInv(r.data)
      setEmailOpen(false)
      push(`Invoice emailed to ${to.join(', ')}.`)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!inv) return <Spinner />

  const draft = inv.status === 'DRAFT'
  const finalized = inv.status === 'FINALIZED'
  const pay = paymentLabel(inv)

  return (
    <>
      <PageHeader
        title={inv.invoice_number ?? 'Draft invoice'}
        description={`${inv.customer_name}${inv.order_number ? ` · order ${inv.order_number}` : ''}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/billing')}>Back</Button>
            <Button variant="outline" onClick={openPdf}>Open PDF</Button>
            {finalized && <Button onClick={openEmail} disabled={busy}>Send email</Button>}
            {draft && <Button variant="outline" onClick={saveDraft} disabled={busy}>Save draft</Button>}
            {draft && <Button disabled={busy} onClick={() => window.confirm('Finalize this invoice? It gets a permanent number and can no longer be changed.') && run(() => api.post(`/billing/invoices/${inv.id}/finalize/`), 'Invoice finalized.')}>Finalize</Button>}
            {draft && <Button variant="danger" disabled={busy} onClick={async () => { if (window.confirm('Delete this draft?')) { await api.delete(`/billing/invoices/${inv.id}/`); navigate('/billing') } }}>Delete draft</Button>}
          </>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-4 text-sm">
        <Badge tone={draft ? 'stone' : inv.status === 'CANCELLED' ? 'red' : 'green'}>{INVOICE_STATUS_LABEL[inv.status]}</Badge>
        <Badge tone={pay === 'Paid' ? 'green' : pay === 'Unpaid' ? 'amber' : 'maroon'}>{pay}</Badge>
        <span>Date {formatDate(inv.invoice_date)}</span>
        {inv.due_date && <span>Due {formatDate(inv.due_date)}</span>}
        <span>{inv.supply_type === 'INTRA' ? 'CGST + SGST' : 'IGST'} · place of supply {inv.place_of_supply}</span>
        {inv.customer_gstin && <span className="font-mono text-xs">GSTIN {inv.customer_gstin}</span>}
        <Link to={`/customers/${inv.customer}`} className="text-forest hover:underline">View customer</Link>
      </div>

      {inv.status === 'CANCELLED' && (
        <div className="mb-6 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          Cancelled {formatDate(inv.cancelled_at)}. Reason: {inv.cancel_reason}. The record is kept for audit.
        </div>
      )}

      {emailOpen && (
        <Card className="mb-6 space-y-4 p-5">
          <div>
            <h2 className="font-semibold text-stone-800">Email invoice to customer</h2>
            <p className="text-xs text-stone-500">The invoice PDF is attached. Separate several addresses with commas.</p>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="To" hint={inv.customer_email ? undefined : 'This customer has no email saved. Enter one, or add it on the customer.'}>
              <Input type="text" value={emailTo} onChange={(e) => setEmailTo(e.target.value)} placeholder="customer@example.com" />
            </Field>
            <Field label="Cc (optional)">
              <Input type="text" value={emailCc} onChange={(e) => setEmailCc(e.target.value)} />
            </Field>
          </div>
          <Field label="Message" hint="You can change or clear this. It goes below the invoice number, amount and balance due.">
            <Textarea rows={3} value={emailMessage} onChange={(e) => setEmailMessage(e.target.value)} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setEmailOpen(false)} disabled={busy}>Close</Button>
            <Button onClick={sendEmail} disabled={busy || !emailTo.trim()}>{busy ? 'Sending…' : 'Send'}</Button>
          </div>
        </Card>
      )}

      <div className="grid gap-6 xl:grid-cols-5">
        <div className="space-y-6 xl:col-span-2">
          <Card className="p-5 text-sm">
            <div className="text-xs font-semibold uppercase text-stone-500">Bill to</div>
            <div className="mt-1 font-semibold">{inv.billing_name}</div>
            <div className="whitespace-pre-line text-stone-600">{inv.billing_address}</div>
            <div className="mt-3 text-xs font-semibold uppercase text-stone-500">Ship to</div>
            <div className="whitespace-pre-line text-stone-600">{inv.delivery_address || '—'}</div>
          </Card>

          <Card className="p-5 text-sm">
            <div className="flex justify-between"><span>Subtotal</span><span className="tabular-nums">{formatMoney(inv.subtotal)}</span></div>
            <div className="flex justify-between text-stone-600"><span>Discount</span><span className="tabular-nums">− {formatMoney(inv.discount_total)}</span></div>
            <div className="flex justify-between"><span>Taxable value</span><span className="tabular-nums">{formatMoney(inv.taxable_total)}</span></div>
            {inv.supply_type === 'INTRA' ? (
              <>
                <div className="flex justify-between text-stone-600"><span>CGST</span><span className="tabular-nums">{formatMoney(inv.cgst_total)}</span></div>
                <div className="flex justify-between text-stone-600"><span>SGST</span><span className="tabular-nums">{formatMoney(inv.sgst_total)}</span></div>
              </>
            ) : (
              <div className="flex justify-between text-stone-600"><span>IGST</span><span className="tabular-nums">{formatMoney(inv.igst_total)}</span></div>
            )}
            <div className="flex justify-between text-stone-600"><span>Round off</span><span className="tabular-nums">{formatMoney(inv.round_off)}</span></div>
            <div className="mt-2 flex justify-between border-t border-stone-200 pt-2 text-base font-semibold text-forest"><span>Grand total</span><span className="tabular-nums">{formatMoney(inv.grand_total)}</span></div>
            <p className="mt-2 text-xs text-stone-500">{inv.amount_in_words}</p>
            {finalized && (
              <div className="mt-3 flex justify-between text-stone-600"><span>Balance due</span><span className="tabular-nums">{formatMoney(inv.balance_due)}</span></div>
            )}
          </Card>

          {inv.emails.length > 0 && (
            <Card className="p-5 text-sm">
              <h2 className="mb-2 font-semibold text-stone-800">Emails sent</h2>
              <ul className="space-y-2">
                {inv.emails.map((m) => (
                  <li key={m.id} className="border-b border-stone-100 pb-2 last:border-0 last:pb-0">
                    <div className="text-stone-800">{m.to}{m.cc ? <span className="text-stone-500"> · cc {m.cc}</span> : null}</div>
                    <div className="text-xs text-stone-500">{formatDateTime(m.sent_at)}{m.sent_by_name ? ` · by ${m.sent_by_name}` : ''}</div>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          {finalized && (
            <Card className="space-y-3 p-5">
              <h2 className="font-semibold text-stone-800">Cancel invoice</h2>
              <p className="text-xs text-stone-500">The number stays used and the record is kept. Use this for a wrong invoice, then issue a new one.</p>
              <Field label="Reason"><Input value={cancelReason} onChange={(e) => setCancelReason(e.target.value)} /></Field>
              <Button variant="danger" className="w-full" disabled={busy || !cancelReason.trim()} onClick={() => run(() => api.post(`/billing/invoices/${inv.id}/cancel/`, { reason: cancelReason }), 'Invoice cancelled.')}>
                Cancel this invoice
              </Button>
            </Card>
          )}

          {draft && (
            <Card className="p-5 text-sm text-stone-600">
              Edit quantities and discounts above, then <span className="font-medium">Save draft</span>. Finalizing locks the invoice.
            </Card>
          )}
        </div>

        <div className="space-y-6 xl:col-span-3">
          <Card>
            <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">Items</div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-stone-200 text-sm">
                <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                  <tr>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3 text-right">Qty</th>
                    <th className="px-4 py-3 text-right">Rate</th>
                    <th className="px-4 py-3 text-right">Disc %</th>
                    <th className="px-4 py-3 text-right">Taxable</th>
                    <th className="px-4 py-3 text-right">GST</th>
                    <th className="px-4 py-3 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100">
                  {inv.items.map((i) => (
                    <tr key={i.id}>
                      <td className="px-4 py-2">
                        <div className="font-medium text-stone-800">{i.product_name}</div>
                        <div className="font-mono text-xs text-stone-500">{i.product_sku}{i.hsn_code ? ` · HSN ${i.hsn_code}` : ''}</div>
                      </td>
                      <td className="px-4 py-2 text-right">
                        {draft ? (
                          <Input inputMode="decimal" className="ml-auto h-8 w-24 text-right" value={edits[i.id]?.quantity ?? ''} onChange={(e) => setEdits({ ...edits, [i.id]: { ...edits[i.id], quantity: e.target.value } })} />
                        ) : <span className="tabular-nums">{Number(i.quantity)} {i.unit}</span>}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums">{formatMoney(i.unit_price)}</td>
                      <td className="px-4 py-2 text-right">
                        {draft ? (
                          <Input inputMode="decimal" className="ml-auto h-8 w-20 text-right" value={edits[i.id]?.discount ?? ''} onChange={(e) => setEdits({ ...edits, [i.id]: { ...edits[i.id], discount: e.target.value } })} />
                        ) : <span className="tabular-nums">{Number(i.discount_percent)}%</span>}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums">{formatMoney(i.taxable_amount)}</td>
                      <td className="px-4 py-2 text-right tabular-nums text-stone-600">{Number(i.gst_percent)}%</td>
                      <td className="px-4 py-2 text-right tabular-nums font-medium">{formatMoney(i.line_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {draft && inv.items.some((i) => i.sales_order_item) && (
              <div className="px-5 py-3 text-xs text-stone-500">Order lines can be billed up to the quantity dispatched and not yet invoiced.</div>
            )}
          </Card>

          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-stone-200 px-5 py-3">
              <span className="font-semibold text-stone-800">Preview</span>
              <span className="text-xs text-stone-500">{draft ? 'Draft: watermarked until finalized' : ''}</span>
            </div>
            {previewUrl ? (
              <iframe title="Invoice preview" src={previewUrl} className="h-[820px] w-full" />
            ) : (
              <div className="p-6 text-sm text-stone-500">Generating preview…</div>
            )}
          </Card>

          {inv.notes && <Card className="p-5 text-sm text-stone-600">{inv.notes}</Card>}
        </div>
      </div>
    </>
  )
}
