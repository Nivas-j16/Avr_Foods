import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Supplier } from '../../types'

const optional = (pattern: RegExp, message: string) =>
  z.string().refine((v) => v.trim() === '' || pattern.test(v.trim()), message)

const schema = z.object({
  name: z.string().trim().min(1, 'Supplier name is required').max(200),
  contact_person: z.string().max(100),
  mobile: optional(/^\d{10}$/, 'Mobile number must be 10 digits'),
  email: optional(/^[^\s@]+@[^\s@]+\.[^\s@]+$/, 'Enter a valid email address'),
  gstin: optional(/^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/, 'Enter a valid 15-character GSTIN'),
  address: z.string().trim().min(1, 'Address is required'),
  state: z.string().trim().min(1, 'State is required'),
  pin_code: z.string().regex(/^\d{6}$/, 'PIN code must be 6 digits'),
  supplied_materials: z.string(),
  payment_terms_days: z.string().refine((v) => /^\d+$/.test(v), 'Enter whole days (0 = on delivery)'),
  is_active: z.boolean(),
})
type FormValues = z.infer<typeof schema>

const empty: FormValues = {
  name: '', contact_person: '', mobile: '', email: '', gstin: '', address: '', state: 'Tamil Nadu',
  pin_code: '', supplied_materials: '', payment_terms_days: '0', is_active: true,
}

export function SupplierForm() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [loading, setLoading] = useState(isEdit)
  const [serverError, setServerError] = useState<string | null>(null)
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: empty,
  })

  useEffect(() => {
    if (!isEdit) return
    api.get<Supplier>(`/suppliers/${id}/`)
      .then(({ data }) => reset({ ...data, payment_terms_days: String(data.payment_terms_days) }))
      .catch((e) => setServerError(apiErrorMessage(e)))
      .finally(() => setLoading(false))
  }, [id, isEdit, reset])

  async function onSubmit(values: FormValues) {
    setServerError(null)
    const payload = { ...values, payment_terms_days: Number(values.payment_terms_days) }
    try {
      const { data } = isEdit ? await api.put<Supplier>(`/suppliers/${id}/`, payload) : await api.post<Supplier>('/suppliers/', payload)
      push(isEdit ? 'Supplier updated.' : `Supplier created (${data.code}).`)
      navigate(`/suppliers/${data.id}`)
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not save the supplier.'))
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title={isEdit ? 'Edit supplier' : 'Add supplier'}
        actions={<Link to="/suppliers"><Button variant="outline">Cancel</Button></Link>}
      />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Supplier name" error={errors.name?.message}><Input {...register('name')} /></Field>
          <Field label="Contact person" error={errors.contact_person?.message}><Input {...register('contact_person')} /></Field>
          <Field label="Mobile" error={errors.mobile?.message}><Input inputMode="numeric" {...register('mobile')} /></Field>
          <Field label="Email" error={errors.email?.message}><Input type="email" {...register('email')} /></Field>
          <Field label="GSTIN" error={errors.gstin?.message}><Input className="uppercase" {...register('gstin')} /></Field>
          <Field label="Payment terms (days)" error={errors.payment_terms_days?.message}><Input inputMode="numeric" {...register('payment_terms_days')} /></Field>
          <div className="md:col-span-2"><Field label="Address" error={errors.address?.message}><Textarea {...register('address')} /></Field></div>
          <Field label="State" error={errors.state?.message}><Input {...register('state')} /></Field>
          <Field label="PIN code" error={errors.pin_code?.message}><Input inputMode="numeric" {...register('pin_code')} /></Field>
          <div className="md:col-span-2">
            <Field label="Materials supplied" error={errors.supplied_materials?.message}>
              <Textarea {...register('supplied_materials')} placeholder="e.g. Idli rice, urad dal, fenugreek" />
            </Field>
          </div>
          <label className="flex items-center gap-2 text-sm text-stone-700">
            <input type="checkbox" className="h-4 w-4 accent-forest" {...register('is_active')} /> Supplier is active
          </label>
        </Card>
        <div className="flex justify-end gap-3">
          <Button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Save supplier'}</Button>
        </div>
      </form>
    </>
  )
}
