import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { api, apiErrorMessage } from '../lib/api'
import { Button, Field, Input } from '../components/ui'

const schema = z.object({ email: z.string().trim().email('Enter a valid email address') })
type FormValues = z.infer<typeof schema>

export function ForgotPassword() {
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: { email: '' } })

  async function onSubmit(values: FormValues) {
    setError(null)
    try {
      await api.post('/auth/otp/request/', { email: values.email, purpose: 'password_reset' })
      navigate(`/reset-password?email=${encodeURIComponent(values.email)}`)
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not send the code. Try again shortly.'))
    }
  }

  return (
    <AuthShell title="Forgot password" subtitle="Enter the email on your account. We will send a verification code.">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        {error && <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
        <Field label="Email" error={errors.email?.message}>
          <Input type="email" autoComplete="email" autoFocus {...register('email')} />
        </Field>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Sending…' : 'Send verification code'}
        </Button>
        <div className="text-center text-sm">
          <Link to="/login" className="text-maroon hover:underline">Back to sign in</Link>
        </div>
      </form>
    </AuthShell>
  )
}

export function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-cream px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <img src="/avr-logo.png" alt="AVR Foods logo" className="mx-auto mb-3 h-20 w-20" />
          <h1 className="text-2xl font-semibold text-maroon">{title}</h1>
          <p className="mt-1 text-sm text-stone-500">{subtitle}</p>
        </div>
        <div className="rounded-xl border border-stone-200 bg-white p-6 shadow-sm">{children}</div>
      </div>
    </div>
  )
}
