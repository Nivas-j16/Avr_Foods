import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useMemo, useState } from 'react'
import { useFieldArray, useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { formatMoney } from '../../lib/format'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Customer, Paginated, PreviewLine, Product, SalesOrder } from '../../types'

const positive = z.string().refine((v) => Number(v) > 0, 'Quantity must be greater than 0')
const percent = z.string().refine((v) => v.trim() !== '' && Number(v) >= 0 && Number(v) <= 100, 'Discount must be 0–100')

const schema = z.object({
  customer: z.string().min(1, 'Select a customer'),
  delivery_address: z.string(),
  order_date: z.string().min(1, 'Order date is required'),
  delivery_date: z.string(),
  notes: z.string(),
  items: z
    .array(z.object({ product: z.string().min(1, 'Select a product'), quantity: positive, discount_percent: percent }))
    .min(1, 'Add at least one product'),
})
type FormValues = z.infer<typeof schema>

const today = () => new Date().toISOString().slice(0, 10)

export function OrderForm() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [customers, setCustomers] = useState<Customer[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [loading, setLoading] = useState(true)
  const [serverError, setServerError] = useState<string | null>(null)
  const [preview, setPreview] = useState<{ lines: PreviewLine[]; taxable_total: string; discount_total: string; subtotal: string } | null>(null)
  const [previewError, setPreviewError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { customer: '', delivery_address: '', order_date: today(), delivery_date: '', notes: '', items: [{ product: '', quantity: '1', discount_percent: '0' }] },
  })
  const items = useFieldArray({ control, name: 'items' })
  const watchedCustomer = useWatch({ control, name: 'customer' })
  const watchedItems = useWatch({ control, name: 'items' })
  const selectedCustomer = customers.find((c) => String(c.id) === watchedCustomer)

  // Load masters
  useEffect(() => {
    Promise.all([
      api.get<Paginated<Customer>>('/customers/', { params: { is_active: true, page_size: 200 } }),
      api.get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } }),
    ])
      .then(([c, p]) => {
        setCustomers(c.data.results)
        setProducts(p.data.results)
      })
      .catch((e) => setServerError(apiErrorMessage(e)))
      .finally(() => { if (!isEdit) setLoading(false) })
  }, [isEdit])

  // Edit mode: load the draft
  useEffect(() => {
    if (!isEdit) return
    api.get<SalesOrder>(`/orders/${id}/`)
      .then(async ({ data }) => {
        if (data.status !== 'DRAFT') {
          setServerError('Only draft orders can be edited.')
          return
        }
        reset({
          customer: String(data.customer),
          delivery_address: data.delivery_address ? String(data.delivery_address) : '',
          order_date: data.order_date,
          delivery_date: data.delivery_date ?? '',
          notes: data.notes,
          items: data.lines.map((l) => ({ product: String(l.product), quantity: String(Number(l.quantity)), discount_percent: String(Number(l.discount_percent)) })),
        })
      })
      .catch((e) => setServerError(apiErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [id, isEdit, reset])

  // Live price preview from the backend, debounced
  const basketKey = useMemo(() => JSON.stringify({ c: watchedCustomer, i: watchedItems }), [watchedCustomer, watchedItems])
  useEffect(() => {
    const valid = watchedCustomer && (watchedItems ?? []).some((i) => i.product)
    if (!valid) { setPreview(null); return }
    const t = setTimeout(() => {
      const payload = {
        customer: Number(watchedCustomer),
        items: (watchedItems ?? [])
          .filter((i) => i.product && Number(i.quantity) > 0)
          .map((i) => ({ product: Number(i.product), quantity: i.quantity, discount_percent: i.discount_percent || '0' })),
      }
      if (payload.items.length === 0) { setPreview(null); return }
      api.post('/orders/preview/', payload)
        .then((r) => { setPreview(r.data); setPreviewError(null) })
        .catch((e) => setPreviewError(apiErrorMessage(e, 'Could not price this order.')))
    }, 400)
    return () => clearTimeout(t)
    // basketKey captures the watched values
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [basketKey])

  async function onSubmit(values: FormValues) {
    setServerError(null)
    const payload = {
      customer: Number(values.customer),
      delivery_address: values.delivery_address ? Number(values.delivery_address) : null,
      order_date: values.order_date,
      delivery_date: values.delivery_date || null,
      notes: values.notes,
      items: values.items.map((i) => ({ product: Number(i.product), quantity: i.quantity, discount_percent: i.discount_percent })),
    }
    try {
      const { data } = isEdit
        ? await api.patch<SalesOrder>(`/orders/${id}/`, payload)
        : await api.post<SalesOrder>('/orders/', payload)
      push(isEdit ? 'Draft updated.' : 'Draft order saved.')
      navigate(`/orders/${data.id}`)
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not save the order.'))
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title={isEdit ? 'Edit draft order' : 'New customer order'}
        description="Prices come from the customer's price list, or the standard price if none is set."
        actions={<Link to="/orders"><Button variant="outline">Cancel</Button></Link>}
      />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Customer" error={errors.customer?.message}>
            <Select {...register('customer')}>
              <option value="">Select customer</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.company_name} ({c.customer_code})</option>)}
            </Select>
          </Field>
          <Field label="Delivery address">
            <Select {...register('delivery_address')} disabled={!selectedCustomer}>
              <option value="">Billing address</option>
              {/* Addresses load with the customer detail below */}
              <CustomerAddressOptions customerId={selectedCustomer?.id} />
            </Select>
          </Field>
          <Field label="Order date" error={errors.order_date?.message}><Input type="date" {...register('order_date')} /></Field>
          <Field label="Delivery date"><Input type="date" {...register('delivery_date')} /></Field>
          <div className="md:col-span-2"><Field label="Notes"><Textarea {...register('notes')} /></Field></div>
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-semibold text-stone-800">Products</h2>
            <Button type="button" variant="outline" onClick={() => items.append({ product: '', quantity: '1', discount_percent: '0' })}>Add product</Button>
          </div>
          {errors.items?.message && <p className="mb-3 text-sm text-red-600">{errors.items.message}</p>}
          <div className="space-y-3">
            {items.fields.map((field, index) => {
              const line = preview?.lines.find((l) => String(l.product) === watchedItems?.[index]?.product)
              return (
                <div key={field.id} className="grid items-end gap-3 md:grid-cols-[2fr_1fr_1fr_1fr_auto]">
                  <Field label={index === 0 ? 'Product' : undefined} error={errors.items?.[index]?.product?.message}>
                    <Select {...register(`items.${index}.product`)}>
                      <option value="">Select product</option>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
                    </Select>
                  </Field>
                  <Field label={index === 0 ? 'Quantity' : undefined} error={errors.items?.[index]?.quantity?.message}>
                    <Input inputMode="decimal" {...register(`items.${index}.quantity`)} />
                  </Field>
                  <Field label={index === 0 ? 'Discount %' : undefined} error={errors.items?.[index]?.discount_percent?.message}>
                    <Input inputMode="decimal" {...register(`items.${index}.discount_percent`)} />
                  </Field>
                  <div className="pb-2 text-right text-sm tabular-nums text-stone-600">
                    {line ? <>{formatMoney(line.unit_price)}/{line.unit}<br /><span className="font-medium text-stone-800">{formatMoney(line.taxable_amount)}</span></> : '—'}
                  </div>
                  <Button type="button" variant="ghost" onClick={() => items.remove(index)} disabled={items.fields.length === 1}>Remove</Button>
                </div>
              )
            })}
          </div>

          <div className="mt-6 flex flex-col items-end gap-1 border-t border-stone-200 pt-4 text-sm">
            {previewError && <p className="text-red-600">{previewError}</p>}
            <div className="flex w-72 justify-between text-stone-600"><span>Subtotal</span><span className="tabular-nums">{formatMoney(preview?.subtotal)}</span></div>
            <div className="flex w-72 justify-between text-stone-600"><span>Discount</span><span className="tabular-nums">− {formatMoney(preview?.discount_total)}</span></div>
            <div className="flex w-72 justify-between text-base font-semibold text-maroon"><span>Order value before GST</span><span className="tabular-nums">{formatMoney(preview?.taxable_total)}</span></div>
            <p className="text-xs text-stone-500">GST is added when the invoice is generated.</p>
          </div>
        </Card>

        <div className="flex justify-end gap-3">
          <Button type="submit" variant="outline" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Save as draft'}</Button>
        </div>
      </form>
    </>
  )
}

function CustomerAddressOptions({ customerId }: { customerId?: number }) {
  const [addresses, setAddresses] = useState<{ id: number; label: string; address: string }[]>([])
  useEffect(() => {
    if (!customerId) { setAddresses([]); return }
    api.get<Customer>(`/customers/${customerId}/`).then((r) => setAddresses(r.data.addresses as { id: number; label: string; address: string }[])).catch(() => setAddresses([]))
  }, [customerId])
  return (
    <>
      {addresses.map((a) => <option key={a.id} value={a.id}>{a.label} — {a.address.split('\n')[0]}</option>)}
    </>
  )
}
