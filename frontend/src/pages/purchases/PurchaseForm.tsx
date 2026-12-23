import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useFieldArray, useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated, PurchaseOrder, RawMaterial, Supplier } from '../../types'

const schema = z.object({
  supplier: z.string().min(1, 'Select a supplier'),
  purchase_date: z.string().min(1, 'Purchase date is required'),
  expected_delivery_date: z.string(),
  notes: z.string(),
  items: z
    .array(z.object({
      material: z.string().min(1, 'Select a material'),
      quantity: z.string().refine((v) => Number(v) > 0, 'Quantity must be greater than 0'),
      rate: z.string().refine((v) => v.trim() === '' || Number(v) >= 0, 'Rate must be zero or more'),
      discount_percent: z.string().refine((v) => v.trim() !== '' && Number(v) >= 0 && Number(v) <= 100, 'Discount must be 0–100'),
    }))
    .min(1, 'Add at least one material'),
})
type FormValues = z.infer<typeof schema>

const today = () => new Date().toISOString().slice(0, 10)

export function PurchaseForm() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [materials, setMaterials] = useState<RawMaterial[]>([])
  const [loading, setLoading] = useState(true)
  const [serverError, setServerError] = useState<string | null>(null)

  const { register, handleSubmit, reset, control, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { supplier: '', purchase_date: today(), expected_delivery_date: '', notes: '', items: [{ material: '', quantity: '1', rate: '', discount_percent: '0' }] },
  })
  const items = useFieldArray({ control, name: 'items' })

  useEffect(() => {
    Promise.all([
      api.get<Paginated<Supplier>>('/suppliers/', { params: { is_active: true, page_size: 200 } }),
      api.get<Paginated<RawMaterial>>('/raw-materials/', { params: { is_active: true, page_size: 200 } }),
    ])
      .then(async ([s, m]) => {
        setSuppliers(s.data.results)
        setMaterials(m.data.results)
        if (isEdit) {
          const { data } = await api.get<PurchaseOrder>(`/purchases/${id}/`)
          if (data.status !== 'DRAFT') {
            setServerError('Only draft purchases can be edited.')
            return
          }
          reset({
            supplier: String(data.supplier),
            purchase_date: data.purchase_date,
            expected_delivery_date: data.expected_delivery_date ?? '',
            notes: data.notes,
            items: data.lines.map((l) => ({
              material: String(l.material),
              quantity: String(Number(l.quantity)),
              rate: String(Number(l.rate)),
              discount_percent: String(Number(l.discount_percent)),
            })),
          })
        }
      })
      .catch((e) => setServerError(apiErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [id, isEdit, reset])

  async function onSubmit(values: FormValues) {
    setServerError(null)
    const payload = {
      supplier: Number(values.supplier),
      purchase_date: values.purchase_date,
      expected_delivery_date: values.expected_delivery_date || null,
      notes: values.notes,
      items: values.items.map((i) => ({
        material: Number(i.material),
        quantity: i.quantity,
        discount_percent: i.discount_percent,
        ...(i.rate.trim() ? { rate: i.rate } : {}),
      })),
    }
    try {
      const { data } = isEdit
        ? await api.patch<PurchaseOrder>(`/purchases/${id}/`, payload)
        : await api.post<PurchaseOrder>('/purchases/', payload)
      push(isEdit ? 'Draft updated.' : 'Draft purchase saved.')
      navigate(`/purchases/${data.id}`)
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not save the purchase.'))
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title={isEdit ? 'Edit draft purchase' : 'New purchase order'}
        description="Rates default to each material's purchase rate. GST comes from the material."
        actions={<Link to="/purchases"><Button variant="outline">Cancel</Button></Link>}
      />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Supplier" error={errors.supplier?.message}>
            <Select {...register('supplier')}>
              <option value="">Select supplier</option>
              {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.code})</option>)}
            </Select>
          </Field>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Purchase date" error={errors.purchase_date?.message}><Input type="date" {...register('purchase_date')} /></Field>
            <Field label="Expected delivery"><Input type="date" {...register('expected_delivery_date')} /></Field>
          </div>
          <div className="md:col-span-2"><Field label="Notes"><Textarea {...register('notes')} /></Field></div>
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-semibold text-stone-800">Materials</h2>
            <Button type="button" variant="outline" onClick={() => items.append({ material: '', quantity: '1', rate: '', discount_percent: '0' })}>Add material</Button>
          </div>
          {errors.items?.message && <p className="mb-3 text-sm text-red-600">{errors.items.message}</p>}
          <div className="space-y-3">
            {items.fields.map((field, index) => (
              <div key={field.id} className="grid items-end gap-3 md:grid-cols-[2fr_1fr_1fr_1fr_auto]">
                <Field label={index === 0 ? 'Material' : undefined} error={errors.items?.[index]?.material?.message}>
                  <Select {...register(`items.${index}.material`)}>
                    <option value="">Select material</option>
                    {materials.map((m) => <option key={m.id} value={m.id}>{m.code} · {m.name} ({m.unit})</option>)}
                  </Select>
                </Field>
                <Field label={index === 0 ? 'Quantity' : undefined} error={errors.items?.[index]?.quantity?.message}>
                  <Input inputMode="decimal" {...register(`items.${index}.quantity`)} />
                </Field>
                <Field label={index === 0 ? 'Rate (₹)' : undefined} error={errors.items?.[index]?.rate?.message}>
                  <Input inputMode="decimal" placeholder="Default" {...register(`items.${index}.rate`)} />
                </Field>
                <Field label={index === 0 ? 'Discount %' : undefined} error={errors.items?.[index]?.discount_percent?.message}>
                  <Input inputMode="decimal" {...register(`items.${index}.discount_percent`)} />
                </Field>
                <Button type="button" variant="ghost" onClick={() => items.remove(index)} disabled={items.fields.length === 1}>Remove</Button>
              </div>
            ))}
          </div>
          <p className="mt-4 text-xs text-stone-500">Totals with GST are calculated and saved when you submit.</p>
        </Card>

        <div className="flex justify-end">
          <Button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Save as draft'}</Button>
        </div>
      </form>
    </>
  )
}
