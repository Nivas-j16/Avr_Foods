import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useState } from 'react'
import { api, apiErrorMessage } from '../lib/api'
import { useToast } from '../store/toast'
import { Button, Field, Input } from '../components/ui'
import { AuthShell } from './ForgotPassword'

const schema = z
  .object({
    email: z.string().trim().email('Enter a valid email address'),
    code: z.string().regex(/^\d{6}$/, 'Enter the 6-digit code from the email'),
    new_password: z.string().min(8, 'Use at least 8 characters'),
    confirm_password: z.string(),
  })
  .refine((v) => v.new_password === v.confirm_password, {
    message: 'Passwords do not match',
    path: ['confirm_password'],
  })
type FormValues = z.infer<typeof schema>

export function ResetPassword() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [error, setError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: params.get('email') ?? '', code: '', new_password: '', confirm_password: '' },
  })

  async function onSubmit(values: FormValues) {
    setError(null)
    try {
      await api.post('/auth/password/reset/', {
        email: values.email,
        code: values.code,
        new_password: values.new_password,
      })
      push('Password updated. Please sign in.')
      navigate('/login', { replace: true })
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not reset the password.'))
    }
  }

  return (
    <AuthShell title="Reset password" subtitle="Enter the code we emailed you and choose a new password.">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        {error && <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
        <Field label="Email" error={errors.email?.message}>
          <Input type="email" {...register('email')} />
        </Field>
        <Field label="Verification code" error={errors.code?.message}>
          <Input inputMode="numeric" maxLength={6} autoFocus {...register('code')} />
        </Field>
        <Field label="New password" error={errors.new_password?.message} hint="At least 8 characters, not too common.">
          <Input type="password" autoComplete="new-password" {...register('new_password')} />
        </Field>
        <Field label="Confirm new password" error={errors.confirm_password?.message}>
          <Input type="password" autoComplete="new-password" {...register('confirm_password')} />
        </Field>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Updating…' : 'Reset password'}
        </Button>
        <div className="text-center text-sm">
          <Link to="/forgot-password" className="text-forest hover:underline">Didn't get a code? Send again</Link>
        </div>
      </form>
    </AuthShell>
  )
}
