import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { Button, ErrorBox, Spinner } from '../../components/ui'
import type { Challan } from '../../types-phase4'

// Print-friendly delivery challan. Use the browser's print dialog (or save as PDF).
// A server-generated PDF comes with Phase 5 (invoices and PDF output).
export function Challan() {
  const { id } = useParams()
  const [c, setC] = useState<Challan | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Challan>(`/dispatch/${id}/challan/`).then((r) => setC(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  if (error) return <ErrorBox message={error} />
  if (!c) return <Spinner />

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-4 flex justify-end gap-2 print:hidden">
        <Button onClick={() => window.print()}>Print challan</Button>
      </div>

      <div className="rounded-xl border border-stone-300 bg-white p-8 text-stone-900 print:border-0 print:p-0">
        <div className="flex items-start justify-between border-b-2 border-maroon pb-4">
          <div className="flex items-center gap-3">
            <img src="/avr-logo.png" alt="AVR Foods logo" className="h-16 w-16" />
            <div>
              <div className="text-2xl font-bold text-maroon">AVR Foods</div>
              <div className="text-xs text-stone-500">Idli and dosa batter manufacturer</div>
            </div>
          </div>
          <div className="text-right">
            <div className="text-xl font-semibold">Delivery Challan</div>
            <div className="mt-1 text-sm">No. <span className="font-mono">{c.dispatch_number}</span></div>
            <div className="text-sm">Date {formatDate(c.dispatch_date)}</div>
            {c.order_number && <div className="text-sm">Order {c.order_number}</div>}
          </div>
        </div>

        <div className="mt-5 grid gap-6 text-sm sm:grid-cols-2">
          <div>
            <div className="text-xs font-semibold uppercase text-stone-500">Deliver to</div>
            <div className="mt-1 font-semibold">{c.customer.name}</div>
            {c.customer.gstin && <div className="font-mono text-xs">GSTIN {c.customer.gstin}</div>}
            <div className="mt-1 whitespace-pre-line">{c.delivery_address}</div>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase text-stone-500">Transport</div>
            <div className="mt-1">Vehicle: <span className="font-medium">{c.vehicle_number || '—'}</span></div>
            <div>Driver: {c.driver_name || '—'} {c.driver_contact && `(${c.driver_contact})`}</div>
          </div>
        </div>

        <table className="mt-6 w-full border-collapse text-sm">
          <thead>
            <tr className="border-y border-stone-300 bg-stone-50 text-left text-xs uppercase text-stone-600">
              <th className="px-3 py-2">#</th>
              <th className="px-3 py-2">Product</th>
              <th className="px-3 py-2">Batch</th>
              <th className="px-3 py-2">Expiry</th>
              <th className="px-3 py-2 text-right">Quantity</th>
            </tr>
          </thead>
          <tbody>
            {c.lines.map((l, i) => (
              <tr key={i} className="border-b border-stone-200">
                <td className="px-3 py-2">{i + 1}</td>
                <td className="px-3 py-2">{l.product_name} <span className="font-mono text-xs text-stone-500">({l.product_sku})</span></td>
                <td className="px-3 py-2 font-mono text-xs">{l.batch_number}</td>
                <td className="px-3 py-2">{formatDate(l.expiry_date)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{Number(l.quantity)} {l.unit}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="font-semibold"><td colSpan={4} className="px-3 py-2 text-right">Total</td><td className="px-3 py-2 text-right tabular-nums">{Number(c.total_quantity)}</td></tr>
          </tfoot>
        </table>

        <div className="mt-12 grid grid-cols-2 gap-10 text-sm">
          <div>
            <div className="border-t border-stone-400 pt-1">Dispatched by</div>
          </div>
          <div>
            <div className="border-t border-stone-400 pt-1">Received by {c.received_by ? <span className="font-medium">— {c.received_by}</span> : '(name and signature)'}</div>
          </div>
        </div>
      </div>
    </div>
  )
}
