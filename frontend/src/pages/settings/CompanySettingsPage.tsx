import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { api, apiErrorMessage } from '../../lib/api'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { CompanySettings } from '../../types-phase5'

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

export function CompanySettingsPage() {
  const push = useToast((s) => s.push)
  const [loaded, setLoaded] = useState<CompanySettings | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [logoFile, setLogoFile] = useState<File | null>(null)
  const { register, handleSubmit, reset, formState: { isSubmitting, isDirty } } = useForm<CompanySettings>()

  useEffect(() => {
    api.get<CompanySettings>('/billing/company/')
      .then((r) => { setLoaded(r.data); reset(r.data) })
      .catch((e) => setError(apiErrorMessage(e, 'Only administrators can change company settings.')))
  }, [reset])

  async function onSubmit(values: CompanySettings) {
    setError(null)
    const { logo: _ignored, ...fields } = values
    try {
      let response
      if (logoFile) {
        const form = new FormData()
        Object.entries(fields).forEach(([k, v]) => form.append(k, String(v ?? '')))
        form.append('logo', logoFile)
        response = await api.patch<CompanySettings>('/billing/company/', form)
      } else {
        response = await api.patch<CompanySettings>('/billing/company/', fields)
      }
      setLoaded(response.data)
      reset(response.data)
      setLogoFile(null)
      push('Company and invoice settings saved.')
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not save the settings.'))
    }
  }

  if (!loaded && !error) return <Spinner />
  if (!loaded) return <ErrorBox message={error ?? 'Could not load settings.'} />

  return (
    <>
      <PageHeader title="Company & invoice settings" description="Printed on every invoice and delivery challan." />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {error && <ErrorBox message={error} />}

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <h2 className="md:col-span-2 font-semibold text-stone-800">Company</h2>
          <Field label="Legal name"><Input {...register('legal_name')} /></Field>
          <Field label="GSTIN" hint="Required for GST invoices"><Input className="uppercase" {...register('gstin')} /></Field>
          <div className="md:col-span-2"><Field label="Registered address"><Textarea {...register('address')} /></Field></div>
          <Field label="State" hint="Invoices to customers in this state use CGST + SGST"><Input {...register('state')} /></Field>
          <Field label="PIN code"><Input inputMode="numeric" {...register('pin_code')} /></Field>
          <Field label="Phone"><Input {...register('phone')} /></Field>
          <Field label="Email"><Input type="email" {...register('email')} /></Field>
          <Field label="Logo" hint={loaded.logo ? 'A logo is set. Upload a new one to replace it.' : 'PNG or JPG, shown at the top of invoices'}>
            <input type="file" accept="image/png,image/jpeg" className="text-sm" onChange={(e) => setLogoFile(e.target.files?.[0] ?? null)} />
          </Field>
        </Card>

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <h2 className="md:col-span-2 font-semibold text-stone-800">Bank details (printed on invoices)</h2>
          <Field label="Bank name"><Input {...register('bank_name')} /></Field>
          <Field label="Branch"><Input {...register('bank_branch')} /></Field>
          <Field label="Account number"><Input {...register('bank_account_number')} /></Field>
          <Field label="IFSC"><Input className="uppercase" {...register('bank_ifsc')} /></Field>
        </Card>

        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <h2 className="md:col-span-2 font-semibold text-stone-800">Invoice numbering</h2>
          <Field label="Invoice prefix" hint="e.g. AVR gives AVR/2026-27/0001"><Input className="uppercase" {...register('invoice_prefix')} /></Field>
          <Field label="Financial year starts in" hint="Invoice numbers restart each financial year">
            <select className="h-10 w-full rounded-md border border-stone-300 bg-white px-3 text-sm" {...register('financial_year_start_month', { valueAsNumber: true })}>
              {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
            </select>
          </Field>
          <div className="md:col-span-2"><Field label="Terms and conditions"><Textarea {...register('invoice_terms')} /></Field></div>
          <div className="md:col-span-2"><Field label="Footer note"><Input {...register('invoice_footer')} /></Field></div>
          <Field label="Authorized signatory"><Input {...register('signatory_name')} /></Field>
          <Field label="Designation"><Input {...register('signatory_designation')} /></Field>
        </Card>

        <div className="flex justify-end">
          <Button type="submit" disabled={isSubmitting || (!isDirty && !logoFile)}>{isSubmitting ? 'Saving…' : 'Save settings'}</Button>
        </div>
      </form>
    </>
  )
}
