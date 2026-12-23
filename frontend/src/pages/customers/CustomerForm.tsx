import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useFieldArray, useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { CUSTOMER_TYPE_LABELS } from '../../lib/format'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Customer } from '../../types'

const optionalPattern = (pattern: RegExp, message: string) =>
  z.string().refine((v) => v.trim() === '' || pattern.test(v.trim()), message)

const addressSchema = z.object({
  label: z.string().trim().min(1, 'Label is required (e.g. Main store)'),
  address: z.string().trim().min(1, 'Address is required'),
  state: z.string().trim().min(1, 'State is required'),
  pin_code: z.string().regex(/^\d{6}$/, 'PIN code must be 6 digits'),
  is_default_delivery: z.boolean(),
})

const schema = z.object({
  company_name: z.string().trim().min(1, 'Company name is required').max(200),
  customer_type: z.enum(['SUPERMARKET', 'RETAIL', 'HOTEL', 'DISTRIBUTOR', 'WHOLESALER', 'OTHER']),
  contact_person: z.string().max(100),
  mobile: optionalPattern(/^\d{10}$/, 'Mobile number must be 10 digits'),
  email: optionalPattern(/^[^\s@]+@[^\s@]+\.[^\s@]+$/, 'Enter a valid email address'),
  gstin: optionalPattern(/^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/, 'Enter a valid 15-character GSTIN'),
  state: z.string().trim().min(1, 'State is required'),
  pin_code: z.string().regex(/^\d{6}$/, 'PIN code must be 6 digits'),
  billing_address: z.string().trim().min(1, 'Billing address is required'),
  credit_limit: z.string().refine((v) => v.trim() !== '' && Number(v) >= 0, 'Credit limit must be zero or more'),
  payment_terms_days: z.string().refine((v) => /^\d+$/.test(v), 'Enter whole days (0 = on delivery)'),
  is_active: z.boolean(),
  addresses: z.array(addressSchema),
})

type FormValues = z.infer<typeof schema>

const emptyValues: FormValues = {
  company_name: '',
  customer_type: 'OTHER',
  contact_person: '',
  mobile: '',
  email: '',
  gstin: '',
  state: 'Tamil Nadu',
  pin_code: '',
  billing_address: '',
  credit_limit: '0',
  payment_terms_days: '0',
  is_active: true,
  addresses: [],
}

export function CustomerForm() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [loading, setLoading] = useState(isEdit)
  const [serverError, setServerError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: emptyValues })

  const addresses = useFieldArray({ control, name: 'addresses' })

  useEffect(() => {
    if (!isEdit) return
    api
      .get<Customer>(`/customers/${id}/`)
      .then(({ data }) =>
        reset({
          company_name: data.company_name,
          customer_type: data.customer_type,
          contact_person: data.contact_person,
          mobile: data.mobile,
          email: data.email,
          gstin: data.gstin,
          state: data.state,
          pin_code: data.pin_code,
          billing_address: data.billing_address,
          credit_limit: data.credit_limit,
          payment_terms_days: String(data.payment_terms_days),
          is_active: data.is_active,
          addresses: data.addresses.map((a) => ({
            label: a.label,
            address: a.address,
            state: a.state,
            pin_code: a.pin_code,
            is_default_delivery: a.is_default_delivery,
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
      payment_terms_days: Number(values.payment_terms_days),
      addresses: values.addresses.map((a, i) => ({ ...a, is_default_delivery: a.is_default_delivery || (i === 0 && !values.addresses.some((x) => x.is_default_delivery)) })),
    }
    try {
      const { data } = isEdit
        ? await api.put<Customer>(`/customers/${id}/`, payload)
        : await api.post<Customer>('/customers/', payload)
      push(isEdit ? 'Customer updated.' : `Customer created (${data.customer_code}).`)
      navigate(`/customers/${data.id}`)
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not save the customer.'))
    }
  }

  if (loading) return <Spinner />

  return (
    <>
      <PageHeader
        title={isEdit ? 'Edit customer' : 'Add customer'}
        description="Billing details, GST registration, credit terms and delivery addresses."
        actions={<Link to="/customers"><Button variant="outline">Cancel</Button></Link>}
      />

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <div className="md:col-span-2 text-sm font-semibold text-stone-500">Company</div>
          <Field label="Company name" error={errors.company_name?.message}>
            <Input {...register('company_name')} />
          </Field>
          <Field label="Customer type" error={errors.customer_type?.message}>
            <Select {...register('customer_type')}>
              {Object.entries(CUSTOMER_TYPE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </Select>
          </Field>
          <Field label="GSTIN" error={errors.gstin?.message} hint="Leave blank for unregistered buyers">
            <Input className="uppercase" {...register('gstin')} />
          </Field>
          <Field label="Contact person" error={errors.contact_person?.message}>
            <Input {...register('contact_person')} />
          </Field>
          <Field label="Mobile" error={errors.mobile?.message}>
            <Input inputMode="numeric" {...register('mobile')} />
          </Field>
          <Field label="Email" error={errors.email?.message}>
            <Input type="email" {...register('email')} />
          </Field>
        </Card>

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <div className="md:col-span-2 text-sm font-semibold text-stone-500">Billing & credit</div>
          <div className="md:col-span-2">
            <Field label="Billing address" error={errors.billing_address?.message}>
              <Textarea {...register('billing_address')} />
            </Field>
          </div>
          <Field label="State" error={errors.state?.message}>
            <Input {...register('state')} />
          </Field>
          <Field label="PIN code" error={errors.pin_code?.message}>
            <Input inputMode="numeric" {...register('pin_code')} />
          </Field>
          <Field label="Credit limit (₹)" error={errors.credit_limit?.message}>
            <Input inputMode="decimal" {...register('credit_limit')} />
          </Field>
          <Field label="Payment terms (days)" error={errors.payment_terms_days?.message} hint="0 = payment on delivery">
            <Input inputMode="numeric" {...register('payment_terms_days')} />
          </Field>
          <label className="flex items-center gap-2 text-sm text-stone-700">
            <input type="checkbox" className="h-4 w-4 accent-maroon" {...register('is_active')} />
            Customer account is active
          </label>
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-semibold text-stone-800">Delivery addresses</h2>
              <p className="text-xs text-stone-500">Add every site that receives goods. One can be the default.</p>
            </div>
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                addresses.append({ label: '', address: '', state: 'Tamil Nadu', pin_code: '', is_default_delivery: addresses.fields.length === 0 })
              }
            >
              Add address
            </Button>
          </div>
          {addresses.fields.length === 0 && <p className="text-sm text-stone-500">No delivery addresses yet.</p>}
          <div className="space-y-4">
            {addresses.fields.map((field, index) => (
              <div key={field.id} className="grid gap-4 rounded-lg border border-stone-200 p-4 md:grid-cols-2">
                <Field label="Label" error={errors.addresses?.[index]?.label?.message}>
                  <Input {...register(`addresses.${index}.label`)} placeholder="e.g. Main store" />
                </Field>
                <Field label="State" error={errors.addresses?.[index]?.state?.message}>
                  <Input {...register(`addresses.${index}.state`)} />
                </Field>
                <div className="md:col-span-2">
                  <Field label="Address" error={errors.addresses?.[index]?.address?.message}>
                    <Textarea {...register(`addresses.${index}.address`)} />
                  </Field>
                </div>
                <Field label="PIN code" error={errors.addresses?.[index]?.pin_code?.message}>
                  <Input inputMode="numeric" {...register(`addresses.${index}.pin_code`)} />
                </Field>
                <div className="flex items-end justify-between gap-3 pb-2">
                  <label className="flex items-center gap-2 text-sm text-stone-700">
                    <input type="checkbox" className="h-4 w-4 accent-maroon" {...register(`addresses.${index}.is_default_delivery`)} />
                    Default delivery
                  </label>
                  <Button type="button" variant="ghost" onClick={() => addresses.remove(index)}>Remove</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>

        <div className="flex justify-end gap-3">
          <Button variant="outline" type="button" onClick={() => navigate('/customers')}>Cancel</Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Saving…' : isEdit ? 'Save changes' : 'Create customer'}
          </Button>
        </div>
      </form>
    </>
  )
}
