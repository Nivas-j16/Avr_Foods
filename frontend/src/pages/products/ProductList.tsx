import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, Search } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { formatMoney, UNIT_LABELS } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Input, PageHeader, Pagination, Select, Spinner } from '../../components/ui'
import type { Paginated, Product, ProductCategory } from '../../types'

const PAGE_SIZE = 20

export function ProductList() {
  const [products, setProducts] = useState<Paginated<Product> | null>(null)
  const [categories, setCategories] = useState<ProductCategory[]>([])
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get<ProductCategory[]>('/products/categories/').then((r) => setCategories(r.data)).catch(() => {})
  }, [])

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .get<Paginated<Product>>('/products/', {
        params: {
          search: debouncedSearch || undefined,
          category: category || undefined,
          is_active: status || undefined,
          page,
        },
      })
      .then((r) => {
        if (!cancelled) {
          setProducts(r.data)
          setError(null)
        }
      })
      .catch((e) => !cancelled && setError(apiErrorMessage(e, 'Could not load products.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [debouncedSearch, category, status, page])

  return (
    <>
      <PageHeader
        title="Products"
        description="Idli, dosa and other food products manufactured and supplied by AVR Foods."
        actions={
          <Link to="/products/new">
            <Button>
              <Plus className="h-4 w-4" /> Add product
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
              placeholder="Search by code, name or description"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1) }}>
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </Select>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <option value="">All statuses</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </Select>
        </div>

        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {loading && !products && <Spinner />}

        {products && products.results.length === 0 && <EmptyState message="No products match these filters." />}

        {products && products.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Unit</th>
                  <th className="px-4 py-3 text-right">Selling price</th>
                  <th className="px-4 py-3 text-right">GST</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {products.results.map((p) => (
                  <tr key={p.id} className="hover:bg-cream/60">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                      <Link to={`/products/${p.id}`} className="text-forest hover:underline">{p.sku}</Link>
                    </td>
                    <td className="px-4 py-3 font-medium text-stone-800">{p.name}</td>
                    <td className="px-4 py-3 text-stone-600">{p.category_name}</td>
                    <td className="px-4 py-3 text-stone-600">{UNIT_LABELS[p.unit] ?? p.unit}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatMoney(p.standard_selling_price)}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{Number(p.gst_percent)}%</td>
                    <td className="px-4 py-3">
                      <Badge tone={p.is_active ? 'green' : 'stone'}>{p.is_active ? 'Active' : 'Inactive'}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {products && (
          <Pagination page={page} count={products.count} pageSize={PAGE_SIZE} onChange={setPage} />
        )}
      </Card>
    </>
  )
}
