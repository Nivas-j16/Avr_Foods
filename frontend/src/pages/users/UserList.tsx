import { useEffect, useState } from 'react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, PageHeader, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { AppUser, Paginated } from '../../types'

// Single-role setup: every user is a Super Admin with full access, so there is no role to pick.
function status(u: AppUser): { label: string; tone: 'stone' | 'green' | 'red' } {
  if (!u.email_verified && !u.is_active) return { label: 'Email not verified', tone: 'stone' }
  if (u.is_active) return { label: 'Active', tone: 'green' }
  return { label: 'Deactivated', tone: 'red' }
}

export function UserList() {
  const push = useToast((s) => s.push)
  const [users, setUsers] = useState<Paginated<AppUser> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [refresh, setRefresh] = useState(0)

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

  return (
    <>
      <PageHeader
        title="Users"
        description="Everyone who signs up and verifies their email is a Super Admin with full access. Deactivate an account to block it; accounts are never deleted."
      />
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
