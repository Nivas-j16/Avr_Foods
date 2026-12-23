import { useEffect, useState } from 'react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { Badge, Button, Card, ErrorBox, PageHeader, Select, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { AppUser, Paginated, Role } from '../../types'

function status(u: AppUser): { label: string; tone: 'stone' | 'amber' | 'green' | 'red' } {
  if (!u.email_verified) return { label: 'Email not verified', tone: 'stone' }
  if (u.is_active) return { label: 'Active', tone: 'green' }
  // Never signed in and not active: waiting for approval. Signed in before and now inactive: deactivated.
  return u.last_login ? { label: 'Deactivated', tone: 'red' } : { label: 'Awaiting approval', tone: 'amber' }
}

export function UserList() {
  const push = useToast((s) => s.push)
  const [users, setUsers] = useState<Paginated<AppUser> | null>(null)
  const [roles, setRoles] = useState<Role[]>([])
  const [error, setError] = useState<string | null>(null)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    api.get<Role[]>('/users/roles/').then((r) => setRoles(r.data)).catch(() => {})
  }, [])

  useEffect(() => {
    api.get<Paginated<AppUser>>('/users/', { params: { page_size: 200 } })
      .then((r) => { setUsers(r.data); setError(null) })
      .catch((e) => setError(apiErrorMessage(e, 'Could not load users. You may not have access to this page.')))
  }, [refresh])

  async function changeRole(u: AppUser, roleId: string) {
    try {
      await api.patch(`/users/${u.id}/`, { role: roleId ? Number(roleId) : null })
      push(`Role updated for ${u.username}.`)
      setRefresh((n) => n + 1)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  async function setActive(u: AppUser, active: boolean) {
    try {
      await api.post(`/users/${u.id}/${active ? 'activate' : 'deactivate'}/`)
      push(active ? `${u.username} approved and can now sign in.` : `${u.username} deactivated.`)
      setRefresh((n) => n + 1)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  return (
    <>
      <PageHeader
        title="Users"
        description="New sign-ups appear here. Assign a role, then approve the account so the person can sign in. Accounts are deactivated, never deleted."
      />
      {error && <ErrorBox message={error} />}
      {!users && !error && <Spinner />}
      {users && (
        <Card>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Username</th>
                  <th className="px-4 py-3">Name and email</th>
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
                      <td className="px-4 py-3 font-mono text-xs">{u.username}</td>
                      <td className="px-4 py-3">
                        <div>{`${u.first_name} ${u.last_name}`.trim() || '—'}</div>
                        <div className="text-xs text-stone-500">{u.email || 'no email'}</div>
                      </td>
                      <td className="px-4 py-3">
                        <Select className="h-9 w-52" value={u.role ?? ''} onChange={(e) => changeRole(u, e.target.value)}>
                          <option value="">No role (no access)</option>
                          {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                        </Select>
                      </td>
                      <td className="px-4 py-3 text-stone-600">{formatDateTime(u.last_login)}</td>
                      <td className="px-4 py-3"><Badge tone={s.tone}>{s.label}</Badge></td>
                      <td className="px-4 py-3 text-right">
                        {u.is_active ? (
                          <Button variant="ghost" onClick={() => setActive(u, false)}>Deactivate</Button>
                        ) : u.email_verified ? (
                          <Button onClick={() => setActive(u, true)} disabled={!u.role}>
                            {u.role ? 'Approve' : 'Assign role first'}
                          </Button>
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
