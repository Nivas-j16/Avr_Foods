import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated, RawMaterial } from '../../types'

export const MATERIAL_CATEGORIES: Record<string, string> = {
  RICE: 'Rice',
  PULSE: 'Dal / pulses',
  SEED_SPICE: 'Fenugreek / seeds / spices',
  SALT: 'Salt',
  OTHER_INGREDIENT: 'Other ingredient',
  PACKAGING: 'Packaging material',
}

export function RawMaterialList() {
  const push = useToast((s) => s.push)
  const [data, setData] = useState<Paginated<RawMaterial> | null>(null)
  const [refresh, setRefresh] = useState(0)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<RawMaterial>>('/raw-materials/', { params: { page_size: 200 } })
      .then((r) => setData(r.data))
      .catch((e) => setError(apiErrorMessage(e, 'Could not load raw materials.')))
  }, [refresh])

  async function toggle(m: RawMaterial) {
    try {
      await api.post(`/raw-materials/${m.id}/${m.is_active ? 'deactivate' : 'activate'}/`)
      push(`${m.name} ${m.is_active ? 'deactivated' : 'activated'}.`)
      setRefresh((n) => n + 1)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  return (
    <>
      <PageHeader
        title="Raw materials"
        description="Ingredients and packaging used in production. Stock levels are tracked in the Inventory module."
        actions={<Link to="/raw-materials/new"><Button><Plus className="h-4 w-4" /> Add material</Button></Link>}
      />
      {error && <ErrorBox message={error} />}
      {!data && !error && <Spinner />}
      {data && (
        <Card>
          {data.results.length === 0 ? <EmptyState message="No raw materials yet." /> : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-stone-200 text-sm">
                <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                  <tr>
                    <th className="px-4 py-3">Code</th>
                    <th className="px-4 py-3">Material</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3">Unit</th>
                    <th className="px-4 py-3 text-right">Purchase rate</th>
                    <th className="px-4 py-3 text-right">GST</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100 bg-white">
                  {data.results.map((m) => (
                    <tr key={m.id}>
                      <td className="px-4 py-3 font-mono text-xs">{m.code}</td>
                      <td className="px-4 py-3 font-medium text-stone-800">{m.name}</td>
                      <td className="px-4 py-3 text-stone-600">{MATERIAL_CATEGORIES[m.category]}</td>
                      <td className="px-4 py-3 text-stone-600">{m.unit}</td>
                      <td className="px-4 py-3 text-right tabular-nums">₹ {Number(m.purchase_rate).toFixed(2)}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{Number(m.gst_percent)}%</td>
                      <td className="px-4 py-3"><Badge tone={m.is_active ? 'green' : 'stone'}>{m.is_active ? 'Active' : 'Inactive'}</Badge></td>
                      <td className="px-4 py-3 text-right">
                        <Link to={`/raw-materials/${m.id}/edit`} className="mr-2 text-forest hover:underline">Edit</Link>
                        <button className="text-stone-500 hover:underline" onClick={() => toggle(m)}>{m.is_active ? 'Deactivate' : 'Activate'}</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </>
  )
}

const schema = z.object({
  code: z.string().trim().min(1, 'Material code is required').max(40),
  name: z.string().trim().min(1, 'Name is required').max(150),
  category: z.enum(['RICE', 'PULSE', 'SEED_SPICE', 'SALT', 'OTHER_INGREDIENT', 'PACKAGING']),
  unit: z.enum(['KG', 'LTR', 'NOS', 'PACK', 'BOX']),
  purchase_rate: z.string().refine((v) => v.trim() !== '' && Number(v) >= 0, 'Rate must be zero or more'),
  gst_percent: z.string().refine((v) => v.trim() !== '' && Number(v) >= 0 && Number(v) <= 28, 'GST must be between 0 and 28'),
  minimum_stock_level: z.string().refine((v) => v.trim() !== '' && Number(v) >= 0, 'Must be zero or more'),
  is_active: z.boolean(),
})
type FormValues = z.infer<typeof schema>

export function RawMaterialForm() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [loading, setLoading] = useState(isEdit)
  const [serverError, setServerError] = useState<string | null>(null)
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { code: '', name: '', category: 'OTHER_INGREDIENT', unit: 'KG', purchase_rate: '0', gst_percent: '0', minimum_stock_level: '0', is_active: true },
  })

  useEffect(() => {
    if (!isEdit) return
    api.get<RawMaterial>(`/raw-materials/${id}/`)
      .then(({ data }) => reset(data))
      .catch((e) => setServerError(apiErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [id, isEdit, reset])

  async function onSubmit(values: FormValues) {
    setServerError(null)
    try {
      if (isEdit) await api.put(`/raw-materials/${id}/`, values)
      else await api.post('/raw-materials/', values)
      push(isEdit ? 'Raw material updated.' : 'Raw material added.')
      navigate('/raw-materials')
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not save the material.'))
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader title={isEdit ? 'Edit raw material' : 'Add raw material'} actions={<Link to="/raw-materials"><Button variant="outline">Cancel</Button></Link>} />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Material code" error={errors.code?.message}><Input {...register('code')} placeholder="e.g. RICE-IDLI" /></Field>
          <Field label="Name" error={errors.name?.message}><Input {...register('name')} /></Field>
          <Field label="Category" error={errors.category?.message}>
            <Select {...register('category')}>
              {Object.entries(MATERIAL_CATEGORIES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </Field>
          <Field label="Unit" error={errors.unit?.message}>
            <Select {...register('unit')}>
              {['KG', 'LTR', 'NOS', 'PACK', 'BOX'].map((u) => <option key={u} value={u}>{u}</option>)}
            </Select>
          </Field>
          <Field label="Purchase rate (₹ per unit)" error={errors.purchase_rate?.message}><Input inputMode="decimal" {...register('purchase_rate')} /></Field>
          <Field label="GST %" error={errors.gst_percent?.message}><Input inputMode="decimal" {...register('gst_percent')} /></Field>
          <Field label="Minimum stock level" error={errors.minimum_stock_level?.message}><Input inputMode="decimal" {...register('minimum_stock_level')} /></Field>
          <label className="flex items-center gap-2 self-end pb-2 text-sm text-stone-700">
            <input type="checkbox" className="h-4 w-4 accent-forest" {...register('is_active')} /> Active
          </label>
        </Card>
        <div className="flex justify-end">
          <Button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Save material'}</Button>
        </div>
      </form>
    </>
  )
}
