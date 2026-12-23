import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { z } from 'zod'
import { api, apiErrorMessage } from '../lib/api'
import { useToast } from '../store/toast'
import { Button, Field, Input } from '../components/ui'
import { AuthShell } from './ForgotPassword'

const schema = z
  .object({
    first_name: z.string().trim().min(1, 'Enter your first name'),
    last_name: z.string().trim(),
    email: z.string().trim().email('Enter a valid email address'),
    password: z.string().min(8, 'Use at least 8 characters'),
    confirm_password: z.string(),
  })
  .refine((v) => v.password === v.confirm_password, { message: 'Passwords do not match', path: ['confirm_password'] })
type SignupForm = z.infer<typeof schema>

export function SignUp() {
  const push = useToast((s) => s.push)
  const [step, setStep] = useState<'form' | 'verify' | 'done'>('form')
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { register, handleSubmit, formState: { errors } } = useForm<SignupForm>({
    resolver: zodResolver(schema),
    defaultValues: { first_name: '', last_name: '', email: '', password: '', confirm_password: '' },
  })

  async function createAccount(values: SignupForm) {
    setError(null)
    setBusy(true)
    try {
      await api.post('/auth/signup/', { ...values, email: values.email.trim().toLowerCase() })
      setEmail(values.email)
      setStep('verify')
      push('We emailed you a 6-digit code.', 'info')
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not create the account.'))
    } finally {
      setBusy(false)
    }
  }

  async function verify() {
    setError(null)
    setBusy(true)
    try {
      await api.post('/auth/signup/verify/', { email, code })
      setStep('done')
    } catch (e) {
      setError(apiErrorMessage(e, 'The code is invalid or has expired.'))
    } finally {
      setBusy(false)
    }
  }

  async function resend() {
    setError(null)
    try {
      await api.post('/auth/signup/resend/', { email })
      push('A new code has been sent.', 'info')
    } catch (e) {
      setError(apiErrorMessage(e))
    }
  }

  if (step === 'done') {
    return (
      <AuthShell title="Email verified" subtitle="Thank you. Your account is almost ready.">
        <p className="text-sm text-stone-600">
          An administrator will review and approve your account, then give you access to the modules you need.
          You will be able to sign in once that is done.
        </p>
        <Link to="/login" className="mt-6 block"><Button className="w-full">Back to sign in</Button></Link>
      </AuthShell>
    )
  }

  if (step === 'verify') {
    return (
      <AuthShell title="Verify your email" subtitle={`Enter the 6-digit code sent to ${email}.`}>
        <div className="space-y-4">
          {error && <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
          <Field label="Verification code">
            <Input inputMode="numeric" maxLength={6} autoFocus value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} />
          </Field>
          <Button className="w-full" disabled={busy || code.length !== 6} onClick={verify}>{busy ? 'Verifying…' : 'Verify email'}</Button>
          <button type="button" className="w-full text-center text-sm text-maroon hover:underline" onClick={resend}>Resend code</button>
        </div>
      </AuthShell>
    )
  }

  return (
    <AuthShell title="Create an account" subtitle="You will need email verification and administrator approval before you can sign in.">
      <form onSubmit={handleSubmit(createAccount)} className="space-y-4">
        {error && <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
        <div className="grid grid-cols-2 gap-3">
          <Field label="First name" error={errors.first_name?.message}><Input autoFocus {...register('first_name')} /></Field>
          <Field label="Last name" error={errors.last_name?.message}><Input {...register('last_name')} /></Field>
        </div>
        <Field label="Work email" error={errors.email?.message}><Input type="email" autoComplete="email" {...register('email')} /></Field>
        <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="new-password" {...register('password')} /></Field>
        <Field label="Confirm password" error={errors.confirm_password?.message}><Input type="password" autoComplete="new-password" {...register('confirm_password')} /></Field>
        <Button type="submit" className="w-full" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</Button>
        <div className="text-center text-sm">
          <Link to="/login" className="text-maroon hover:underline">Already have an account? Sign in</Link>
        </div>
      </form>
    </AuthShell>
  )
}
