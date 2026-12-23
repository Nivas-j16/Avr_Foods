import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { api, apiErrorMessage } from '../lib/api'
import { useAuthStore } from '../store/auth'
import { useToast } from '../store/toast'
import type { CurrentUser } from '../types'
import { Button, Field, Input } from '../components/ui'
import { cn } from '../lib/utils'

const passwordSchema = z.object({
  email: z.string().trim().email('Enter the email address on your account'),
  password: z.string().min(1, 'Enter your password'),
})
type PasswordForm = z.infer<typeof passwordSchema>

interface LoginResponse {
  access: string
  refresh: string
  user: CurrentUser
}

type Mode = 'password' | 'code'

export function Login() {
  const accessToken = useAuthStore((s) => s.accessToken)
  const setSession = useAuthStore((s) => s.setSession)
  const navigate = useNavigate()
  const location = useLocation()
  const push = useToast((s) => s.push)
  const [mode, setMode] = useState<Mode>('password')
  const [serverError, setServerError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<PasswordForm>({ resolver: zodResolver(passwordSchema), defaultValues: { email: '', password: '' } })

  // Email-code sign-in state
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [codeSent, setCodeSent] = useState(false)
  const [busy, setBusy] = useState(false)

  if (accessToken) {
    const from = (location.state as { from?: string } | null)?.from ?? '/'
    return <Navigate to={from} replace />
  }

  function finishLogin(data: LoginResponse) {
    setSession(data.access, data.refresh, data.user)
    navigate('/', { replace: true })
  }

  async function onPasswordSubmit(values: PasswordForm) {
    setServerError(null)
    try {
      const { data } = await api.post<LoginResponse>('/auth/login/', values)
      finishLogin(data)
    } catch (error) {
      setServerError(apiErrorMessage(error, 'Login failed. Check your email and password.'))
    }
  }

  async function sendCode() {
    setServerError(null)
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setServerError('Enter the email address on your account.')
      return
    }
    setBusy(true)
    try {
      await api.post('/auth/otp/request/', { email: email.trim(), purpose: 'login' })
      setCodeSent(true)
      push('If the email is registered, a code has been sent.', 'info')
    } catch (error) {
      setServerError(apiErrorMessage(error, 'Could not send the code. Try again shortly.'))
    } finally {
      setBusy(false)
    }
  }

  async function verifyCode() {
    setServerError(null)
    setBusy(true)
    try {
      const { data } = await api.post<LoginResponse>('/auth/otp/login/', { email: email.trim(), code: code.trim() })
      finishLogin(data)
    } catch (error) {
      setServerError(apiErrorMessage(error, 'The code is invalid or has expired.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-cream px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <img src="/avr-logo.png" alt="AVR Foods logo" className="mx-auto mb-3 h-24 w-24" />
          <h1 className="text-2xl font-semibold text-maroon">AVR Foods</h1>
          <p className="mt-1 text-sm text-stone-500">Sign in to continue</p>
        </div>

        <div className="space-y-4 rounded-xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="grid grid-cols-2 rounded-md bg-cream p-1 text-sm">
            {(['password', 'code'] as Mode[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => { setMode(m); setServerError(null) }}
                className={cn('rounded py-1.5 font-medium', mode === m ? 'bg-white text-maroon shadow-sm' : 'text-stone-500')}
              >
                {m === 'password' ? 'Password' : 'Email code'}
              </button>
            ))}
          </div>

          {serverError && (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{serverError}</div>
          )}

          {mode === 'password' && (
            <form onSubmit={handleSubmit(onPasswordSubmit)} className="space-y-4">
              <Field label="Email" error={errors.email?.message}>
                <Input type="email" autoComplete="email" autoFocus {...register('email')} />
              </Field>
              <Field label="Password" error={errors.password?.message}>
                <Input type="password" autoComplete="current-password" {...register('password')} />
              </Field>
              <Button type="submit" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? 'Signing in…' : 'Sign in'}
              </Button>
              <div className="flex justify-between text-sm">
                <Link to="/forgot-password" className="text-maroon hover:underline">Forgot password?</Link>
                <Link to="/signup" className="text-maroon hover:underline">Create an account</Link>
              </div>
            </form>
          )}

          {mode === 'code' && (
            <div className="space-y-4">
              <Field label="Account email" hint="We will email a 6-digit code to this address.">
                <Input
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={codeSent}
                />
              </Field>
              {!codeSent && (
                <Button className="w-full" onClick={sendCode} disabled={busy}>
                  {busy ? 'Sending…' : 'Send code'}
                </Button>
              )}
              {codeSent && (
                <>
                  <Field label="Verification code">
                    <Input
                      inputMode="numeric"
                      maxLength={6}
                      placeholder="6-digit code"
                      value={code}
                      onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
                    />
                  </Field>
                  <Button className="w-full" onClick={verifyCode} disabled={busy || code.length !== 6}>
                    {busy ? 'Verifying…' : 'Verify and sign in'}
                  </Button>
                  <button type="button" className="w-full text-center text-sm text-maroon hover:underline" onClick={sendCode} disabled={busy}>
                    Resend code
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
