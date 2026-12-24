import { useEffect, useState } from 'react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, Field, Input, PageHeader, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { AppUser, Paginated } from '../../types'

// Single-role setup: every user is a Super Admin with full access, so there is no role to pick.
// There is no public sign-up: users are added here by an administrator.
function status(u: AppUser): { label: string; tone: 'stone' | 'green' | 'red' } {
  if (!u.email_verified && !u.is_active) return { label: 'Email not verified', tone: 'stone' }
  if (u.is_active) return { label: 'Active', tone: 'green' }
  return { label: 'Deactivated', tone: 'red' }
}

const EMPTY_FORM = { first_name: '', last_name: '', email: '', phone: '', password: '', confirm: '' }

export function UserList() {
  const push = useToast((s) => s.push)
  const [users, setUsers] = useState<Paginated<AppUser> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [refresh, setRefresh] = useState(0)
  const [adding, setAdding] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [formErrors, setFormErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    api.get<Paginated<AppUser>>('/users/', { params: { page_size: 200 } })
      .then((r) => { setUsers(r.data); setError(null) })
      .catch((e) => setError(apiErrorMessage(e, 'Could not load users. You may not have access to this page.')))
  }, [refresh])

  async function setActive(u: AppUser, active: boolean) {
    try {
      await api.post(`/users/${u.id}/${active ? 'activate' : 'deactivate'}/`)
      push(active ? `${u.email} can sign in again.` : `${u.email} deactivated.`)
      setRefresh((n) => n + 1)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  function field(name: keyof typeof EMPTY_FORM) {
    return {
      value: form[name],
      onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [name]: e.target.value }),
    }
  }

  async function addUser(e: React.FormEvent) {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!form.first_name.trim()) errs.first_name = 'Enter a first name.'
    if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) errs.email = 'Enter a valid email address.'
    if (form.password.length < 8) errs.password = 'Use at least 8 characters.'
    else if (form.password !== form.confirm) errs.confirm = 'The passwords do not match.'
    setFormErrors(errs)
    if (Object.keys(errs).length) return
    setSaving(true)
    try {
      const { confirm: _confirm, ...body } = form
      await api.post('/users/', { ...body, email: form.email.trim().toLowerCase() })
      push(`${form.email.trim().toLowerCase()} added. They can sign in now.`)
      setForm(EMPTY_FORM)
      setAdding(false)
      setRefresh((n) => n + 1)
    } catch (err) {
      const data = (err as { response?: { data?: Record<string, unknown> } }).response?.data
      if (data && typeof data === 'object' && !('detail' in data)) {
        setFormErrors(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, Array.isArray(v) ? v.join(' ') : String(v)])))
      } else {
        push(apiErrorMessage(err), 'error')
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader
        title="Users"
        description="Every user is a Super Admin with full access. Add staff here; deactivate an account to block it. Accounts are never deleted."
        actions={!adding && <Button onClick={() => { setForm(EMPTY_FORM); setFormErrors({}); setAdding(true) }}>Add user</Button>}
      />
      {adding && (
        <Card className="mb-6 p-5">
          <form onSubmit={addUser} className="space-y-4" noValidate>
            <div>
              <h2 className="font-semibold text-stone-800">Add user</h2>
              <p className="text-xs text-stone-500">Give the user their email and password. They can change it later with Forgot password.</p>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="First name" error={formErrors.first_name}><Input {...field('first_name')} /></Field>
              <Field label="Last name" error={formErrors.last_name}><Input {...field('last_name')} /></Field>
              <Field label="Email" error={formErrors.email}><Input type="email" autoComplete="off" {...field('email')} /></Field>
              <Field label="Phone (optional)" error={formErrors.phone}><Input {...field('phone')} /></Field>
              <Field label="Password" error={formErrors.password}><Input type="password" autoComplete="new-password" {...field('password')} /></Field>
              <Field label="Confirm password" error={formErrors.confirm}><Input type="password" autoComplete="new-password" {...field('confirm')} /></Field>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setAdding(false)} disabled={saving}>Close</Button>
              <Button type="submit" disabled={saving}>{saving ? 'Adding…' : 'Add user'}</Button>
            </div>
          </form>
        </Card>
      )}
      {error && <ErrorBox message={error} />}
      {!users && !error && <Spinner />}
      {users && (
        <Card>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Last login</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {users.results.map((u) => {
                  const s = status(u)
                  return (
                    <tr key={u.id}>
                      <td className="px-4 py-3 font-medium">{`${u.first_name} ${u.last_name}`.trim() || '—'}</td>
                      <td className="px-4 py-3 text-stone-600">{u.email || 'no email'}</td>
                      <td className="px-4 py-3 text-stone-600">{u.role_name ?? 'Super Admin'}</td>
                      <td className="px-4 py-3 text-stone-600">{formatDateTime(u.last_login)}</td>
                      <td className="px-4 py-3"><Badge tone={s.tone}>{s.label}</Badge></td>
                      <td className="px-4 py-3 text-right">
                        {u.is_active ? (
                          <Button variant="ghost" onClick={() => setActive(u, false)}>Deactivate</Button>
                        ) : u.email_verified ? (
                          <Button variant="outline" onClick={() => setActive(u, true)}>Reactivate</Button>
                        ) : null}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  )
}
