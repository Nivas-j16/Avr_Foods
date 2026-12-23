import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, Search } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { Badge, Button, Card, EmptyState, ErrorBox, Input, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Paginated, Supplier } from '../../types'

export function SupplierList() {
  const [data, setData] = useState<Paginated<Supplier> | null>(null)
  const [search, setSearch] = useState('')
  const [debounced, setDebounced] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => { setDebounced(search); setPage(1) }, 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cancelled = false
    api
      .get<Paginated<Supplier>>('/suppliers/', { params: { search: debounced || undefined, is_active: status || undefined, page } })
      .then((r) => !cancelled && (setData(r.data), setError(null)))
      .catch((e) => !cancelled && setError(apiErrorMessage(e, 'Could not load suppliers.')))
    return () => { cancelled = true }
  }, [debounced, status, page])

  return (
    <>
      <PageHeader
        title="Suppliers"
        description="Raw material and packaging suppliers."
        actions={<Link to="/suppliers/new"><Button><Plus className="h-4 w-4" /> Add supplier</Button></Link>}
      />
      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-3">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
            <Input className="pl-9" placeholder="Search by code, name, contact, GSTIN or material" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </Select>
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No suppliers found." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Supplier</th>
                  <th className="px-4 py-3">Supplies</th>
                  <th className="px-4 py-3">State</th>
                  <th className="px-4 py-3">Contact</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((s) => (
                  <tr key={s.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/suppliers/${s.id}`} className="text-forest hover:underline">{s.code}</Link>
                    </td>
                    <td className="px-4 py-3 font-medium text-stone-800">{s.name}</td>
                    <td className="max-w-xs truncate px-4 py-3 text-stone-600">{s.supplied_materials || '—'}</td>
                    <td className="px-4 py-3 text-stone-600">{s.state}</td>
                    <td className="px-4 py-3 text-stone-600">{s.contact_person || '—'}{s.mobile ? ` · ${s.mobile}` : ''}</td>
                    <td className="px-4 py-3"><Badge tone={s.is_active ? 'green' : 'stone'}>{s.is_active ? 'Active' : 'Inactive'}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pagination page={page} count={data.count} onChange={setPage} />}
      </Card>
    </>
  )
}
