import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useFieldArray, useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { UNIT_CODES, UNIT_LABELS } from '../../lib/format'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Product, ProductCategory } from '../../types'

const nonNegativeNumber = (label: string) =>
  z.string().refine((v) => v.trim() !== '' && !Number.isNaN(Number(v)) && Number(v) >= 0, `${label} must be zero or more`)

const schema = z.object({
  sku: z.string().trim().min(1, 'Product code is required').max(40, 'Maximum 40 characters'),
  name: z.string().trim().min(1, 'Name is required').max(150, 'Maximum 150 characters'),
  hsn_code: z.string().trim().refine((v) => v === '' || /^\d{4,8}$/.test(v), 'HSN code must be 4 to 8 digits'),
  category: z.string().min(1, 'Select a category'),
  description: z.string(),
  unit: z.enum(UNIT_CODES),
  standard_purchase_cost: nonNegativeNumber('Purchase cost'),
  standard_selling_price: nonNegativeNumber('Selling price'),
  gst_percent: z
    .string()
    .refine((v) => v.trim() !== '' && Number(v) >= 0 && Number(v) <= 28, 'GST must be between 0 and 28'),
  minimum_stock_level: nonNegativeNumber('Minimum stock level'),
  shelf_life_days: z.string().refine((v) => /^\d+$/.test(v), 'Enter whole days (0 or more)'),
  storage_instructions: z.string(),
  is_active: z.boolean(),
  units: z.array(
    z.object({
      unit: z.enum(UNIT_CODES),
      conversion_to_base: z
        .string()
        .refine((v) => Number(v) > 0, 'Conversion must be greater than 0'),
      is_default: z.boolean(),
    }),
  ),
})

type FormValues = z.infer<typeof schema>

const emptyValues: FormValues = {
  sku: '',
  name: '',
  hsn_code: '',
  category: '',
  description: '',
  unit: 'KG',
  standard_purchase_cost: '0',
  standard_selling_price: '0',
  gst_percent: '0',
  minimum_stock_level: '0',
  shelf_life_days: '0',
  storage_instructions: '',
  is_active: true,
  units: [],
}

export function ProductForm() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [categories, setCategories] = useState<ProductCategory[]>([])
  const [loading, setLoading] = useState(isEdit)
  const [serverError, setServerError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: emptyValues })

  const units = useFieldArray({ control, name: 'units' })

  useEffect(() => {
    api.get<ProductCategory[]>('/products/categories/').then((r) => setCategories(r.data)).catch(() => {})
  }, [])

  useEffect(() => {
    if (!isEdit) return
    api
      .get<Product>(`/products/${id}/`)
      .then(({ data }) =>
        reset({
          sku: data.sku,
          name: data.name,
          hsn_code: data.hsn_code ?? '',
          category: String(data.category),
          description: data.description,
          unit: data.unit,
          standard_purchase_cost: data.standard_purchase_cost,
          standard_selling_price: data.standard_selling_price,
          gst_percent: data.gst_percent,
          minimum_stock_level: data.minimum_stock_level,
          shelf_life_days: String(data.shelf_life_days),
          storage_instructions: data.storage_instructions,
          is_active: data.is_active,
          units: data.units.map((u) => ({
            unit: u.unit,
            conversion_to_base: u.conversion_to_base,
            is_default: u.is_default,
          })),
        }),
      )
      .catch((e) => setServerError(apiErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [id, isEdit, reset])

  async function onSubmit(values: FormValues) {
    setServerError(null)
    const payload = {
      ...values,
      category: Number(values.category),
      shelf_life_days: Number(values.shelf_life_days),
    }
    try {
      if (isEdit) await api.put(`/products/${id}/`, payload)
      else await api.post('/products/', payload)
      push(isEdit ? 'Product updated.' : 'Product created.')
      navigate('/products')
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not save the product.'))
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title={isEdit ? 'Edit product' : 'Add product'}
        description="Standard price, GST and units. Customer-specific prices are set on the customer record."
        actions={<Link to="/products"><Button variant="outline">Cancel</Button></Link>}
      />

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Product code / SKU" error={errors.sku?.message}>
            <Input {...register('sku')} placeholder="e.g. IDL-500" />
          </Field>
          <Field label="Product name" error={errors.name?.message}>
            <Input {...register('name')} placeholder="e.g. Idli Batter 500 g" />
          </Field>
          <Field label="HSN code" error={errors.hsn_code?.message} hint="Required on GST invoices. Ask your accountant.">
            <Input inputMode="numeric" {...register('hsn_code')} placeholder="e.g. 19019090" />
          </Field>
          <Field label="Category" error={errors.category?.message}>
            <Select {...register('category')}>
              <option value="">Select category</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
          </Field>
          <Field label="Base unit" error={errors.unit?.message}>
            <Select {...register('unit')}>
              {UNIT_CODES.map((u) => (
                <option key={u} value={u}>{UNIT_LABELS[u]}</option>
              ))}
            </Select>
          </Field>
          <div className="md:col-span-2">
            <Field label="Description" error={errors.description?.message}>
              <Textarea {...register('description')} />
            </Field>
          </div>
        </Card>

        <Card className="grid gap-5 p-6 md:grid-cols-3">
          <Field label="Standard purchase cost (₹)" error={errors.standard_purchase_cost?.message}>
            <Input inputMode="decimal" {...register('standard_purchase_cost')} />
          </Field>
          <Field label="Standard selling price (₹)" error={errors.standard_selling_price?.message}>
            <Input inputMode="decimal" {...register('standard_selling_price')} />
          </Field>
          <Field label="GST %" error={errors.gst_percent?.message} hint="Typical slabs: 0, 5, 12, 18">
            <Input inputMode="decimal" {...register('gst_percent')} />
          </Field>
          <Field label="Minimum stock level" error={errors.minimum_stock_level?.message}>
            <Input inputMode="decimal" {...register('minimum_stock_level')} />
          </Field>
          <Field label="Shelf life (days)" error={errors.shelf_life_days?.message}>
            <Input inputMode="numeric" {...register('shelf_life_days')} />
          </Field>
          <label className="flex items-center gap-2 self-end pb-2 text-sm text-stone-700">
            <input type="checkbox" className="h-4 w-4 accent-maroon" {...register('is_active')} />
            Product is active
          </label>
          <div className="md:col-span-3">
            <Field label="Storage instructions">
              <Textarea {...register('storage_instructions')} placeholder="e.g. Keep refrigerated at 4–6 °C" />
            </Field>
          </div>
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-semibold text-stone-800">Alternative units</h2>
              <p className="text-xs text-stone-500">Sell in packs or boxes. Conversion = how many base units one unit equals.</p>
            </div>
            <Button
              variant="outline"
              type="button"
              onClick={() => units.append({ unit: 'PACK', conversion_to_base: '1', is_default: units.fields.length === 0 })}
            >
              Add unit
            </Button>
          </div>
          {units.fields.length === 0 && <p className="text-sm text-stone-500">No alternative units.</p>}
          <div className="space-y-3">
            {units.fields.map((field, index) => (
              <div key={field.id} className="grid items-end gap-3 md:grid-cols-[1fr_1fr_auto_auto]">
                <Field label="Unit">
                  <Select {...register(`units.${index}.unit`)}>
                    {UNIT_CODES.map((u) => (
                      <option key={u} value={u}>{UNIT_LABELS[u]}</option>
                    ))}
                  </Select>
                </Field>
                <Field label="1 unit = base units" error={errors.units?.[index]?.conversion_to_base?.message}>
                  <Input inputMode="decimal" {...register(`units.${index}.conversion_to_base`)} />
                </Field>
                <label className="flex items-center gap-2 pb-2 text-sm text-stone-700">
                  <input type="checkbox" className="h-4 w-4 accent-maroon" {...register(`units.${index}.is_default`)} />
                  Default
                </label>
                <Button variant="ghost" type="button" onClick={() => units.remove(index)}>Remove</Button>
              </div>
            ))}
          </div>
        </Card>

        <div className="flex justify-end gap-3">
          <Button variant="outline" type="button" onClick={() => navigate('/products')}>Cancel</Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Saving…' : isEdit ? 'Save changes' : 'Create product'}
          </Button>
        </div>
      </form>
    </>
  )
}
