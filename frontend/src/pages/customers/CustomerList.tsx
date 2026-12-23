import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, Search } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { CUSTOMER_TYPE_LABELS, formatMoney } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Input, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Customer, Paginated } from '../../types'

const PAGE_SIZE = 20

export function CustomerList() {
  const [customers, setCustomers] = useState<Paginated<Customer> | null>(null)
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [customerType, setCustomerType] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cancelled = false
    api
      .get<Paginated<Customer>>('/customers/', {
        params: {
          search: debouncedSearch || undefined,
          customer_type: customerType || undefined,
          is_active: status || undefined,
          page,
        },
      })
      .then((r) => {
        if (!cancelled) {
          setCustomers(r.data)
          setError(null)
        }
      })
      .catch((e) => !cancelled && setError(apiErrorMessage(e, 'Could not load customers.')))
    return () => {
      cancelled = true
    }
  }, [debouncedSearch, customerType, status, page])

  return (
    <>
      <PageHeader
        title="Customers"
        description="Supermarkets, retail shops, hotels, distributors and other enterprise customers."
        actions={
          <Link to="/customers/new">
            <Button>
              <Plus className="h-4 w-4" /> Add customer
            </Button>
          </Link>
        }
      />

      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-4">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
            <Input
              className="pl-9"
              placeholder="Search by ID, company, contact, mobile or GSTIN"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select value={customerType} onChange={(e) => { setCustomerType(e.target.value); setPage(1) }}>
            <option value="">All customer types</option>
            {Object.entries(CUSTOMER_TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </Select>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </Select>
        </div>

        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!customers && !error && <Spinner />}
        {customers && customers.results.length === 0 && <EmptyState message="No customers match these filters." />}

        {customers && customers.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Customer ID</th>
                  <th className="px-4 py-3">Company</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">State</th>
                  <th className="px-4 py-3">GSTIN</th>
                  <th className="px-4 py-3">Contact</th>
                  <th className="px-4 py-3 text-right">Credit limit</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {customers.results.map((c) => (
                  <tr key={c.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/customers/${c.id}`} className="text-maroon hover:underline">{c.customer_code}</Link>
                    </td>
                    <td className="px-4 py-3 font-medium text-stone-800">{c.company_name}</td>
                    <td className="px-4 py-3 text-stone-600">{CUSTOMER_TYPE_LABELS[c.customer_type]}</td>
                    <td className="px-4 py-3 text-stone-600">{c.state}</td>
                    <td className="px-4 py-3 font-mono text-xs text-stone-600">{c.gstin || '—'}</td>
                    <td className="px-4 py-3 text-stone-600">{c.contact_person || '—'}{c.mobile ? ` · ${c.mobile}` : ''}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(c.credit_limit)}</td>
                    <td className="px-4 py-3">
                      <Badge tone={c.is_active ? 'green' : 'stone'}>{c.is_active ? 'Active' : 'Inactive'}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {customers && <Pagination page={page} count={customers.count} pageSize={PAGE_SIZE} onChange={setPage} />}
      </Card>
    </>
  )
}
