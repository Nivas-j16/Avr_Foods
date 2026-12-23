import {
  forwardRef,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react'
import { cn } from '../lib/utils'
import { useToast } from '../store/toast'

// Reusable UI primitives in the shadcn/ui style (Tailwind; forest green primary, maroon accent, cream/ivory surfaces).

type ButtonVariant = 'primary' | 'outline' | 'ghost' | 'danger'

const buttonVariants: Record<ButtonVariant, string> = {
  primary: 'bg-forest text-white shadow-sm hover:bg-forest-dark',
  outline: 'border border-forest/25 bg-ivory text-forest hover:bg-forest-mist',
  ghost: 'text-forest hover:bg-forest-mist',
  danger: 'bg-red-600 text-white hover:bg-red-700',
}

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }
>(({ className, variant = 'primary', type = 'button', ...props }, ref) => (
  <button
    ref={ref}
    type={type}
    className={cn(
      'inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition',
      'focus:outline-none focus-visible:ring-2 focus-visible:ring-forest/40',
      'disabled:pointer-events-none disabled:opacity-50',
      buttonVariants[variant],
      className,
    )}
    {...props}
  />
))
Button.displayName = 'Button'

const controlBase =
  'w-full rounded-lg border border-stone-300 bg-white px-3 text-sm text-stone-800 ' +
  'focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest/20 disabled:bg-stone-100'

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input ref={ref} className={cn(controlBase, 'h-10', className)} {...props} />
  ),
)
Input.displayName = 'Input'

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...props }, ref) => (
    <select ref={ref} className={cn(controlBase, 'h-10', className)} {...props}>
      {children}
    </select>
  ),
)
Select.displayName = 'Select'

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea ref={ref} className={cn(controlBase, 'min-h-20 py-2', className)} {...props} />
  ),
)
Textarea.displayName = 'Textarea'

export function Field({ label, error, children, hint }: { label?: string; error?: string; hint?: string; children: ReactNode }) {
  // Wrapping the control in the label links them: screen readers announce the label,
  // and clicking the label focuses the input.
  return (
    <div className="space-y-1.5">
      <label className="block space-y-1.5">
        {label && <span className="block text-sm font-medium text-stone-700">{label}</span>}
        {children}
      </label>
      {hint && !error && <p className="text-xs text-stone-500">{hint}</p>}
      {error && <p className="text-xs text-red-600" role="alert">{error}</p>}
    </div>
  )
}

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn('rounded-2xl border border-[#EFE6D2] bg-ivory shadow-[0_2px_10px_rgba(60,45,20,0.06)]', className)}>{children}</div>
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold text-forest-dark">{title}</h1>
        {description && <p className="mt-1 text-sm text-stone-500">{description}</p>}
      </div>
      {actions && <div className="flex gap-2">{actions}</div>}
    </div>
  )
}

const badgeTones = {
  green: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  amber: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  red: 'bg-red-50 text-red-700 ring-red-600/20',
  stone: 'bg-stone-100 text-stone-600 ring-stone-500/20',
  maroon: 'bg-maroon/10 text-maroon ring-maroon/20',
}

export function Badge({ tone = 'stone', children }: { tone?: keyof typeof badgeTones; children: ReactNode }) {
  return (
    <span className={cn('inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset', badgeTones[tone])}>
      {children}
    </span>
  )
}

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-10 text-sm text-stone-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-forest border-t-transparent" />
      {label}
    </div>
  )
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{message}</div>
}

export function EmptyState({ message }: { message: string }) {
  return <div className="py-12 text-center text-sm text-stone-500">{message}</div>
}

export function Pagination({
  page,
  count,
  pageSize = 20,
  onChange,
}: {
  page: number
  count: number
  pageSize?: number
  onChange: (page: number) => void
}) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize))
  if (count === 0) return null
  return (
    <div className="flex items-center justify-between border-t border-stone-200 px-4 py-3 text-sm text-stone-600">
      <span>
        Page {page} of {totalPages} · {count} records
      </span>
      <div className="flex gap-2">
        <Button variant="outline" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          Previous
        </Button>
        <Button variant="outline" disabled={page >= totalPages} onClick={() => onChange(page + 1)}>
          Next
        </Button>
      </div>
    </div>
  )
}

export function Toaster() {
  const { toasts, dismiss } = useToast()
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2">
      {toasts.map((t) => (
        <button
          key={t.id}
          onClick={() => dismiss(t.id)}
          className={cn(
            'pointer-events-auto rounded-lg px-4 py-3 text-left text-sm text-white shadow-lg',
            t.tone === 'success' && 'bg-emerald-600',
            t.tone === 'error' && 'bg-red-600',
            t.tone === 'info' && 'bg-forest',
          )}
        >
          {t.message}
        </button>
      ))}
    </div>
  )
}
