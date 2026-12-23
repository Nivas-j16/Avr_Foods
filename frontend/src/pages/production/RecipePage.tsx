import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated, Product, RawMaterial } from '../../types'
import type { RecipeItem } from '../../types-phase3'

export function RecipePage() {
  const push = useToast((s) => s.push)
  const [products, setProducts] = useState<Product[]>([])
  const [materials, setMaterials] = useState<RawMaterial[]>([])
  const [productId, setProductId] = useState('')
  const [items, setItems] = useState<RecipeItem[] | null>(null)
  const [material, setMaterial] = useState('')
  const [qty, setQty] = useState('')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } }).then((r) => setProducts(r.data.results)).catch(() => {})
    api.get<Paginated<RawMaterial>>('/raw-materials/', { params: { is_active: true, page_size: 200 } }).then((r) => setMaterials(r.data.results)).catch(() => {})
  }, [])

  function load(pid: string) {
    setProductId(pid)
    setItems(null)
    if (!pid) return
    api.get<Paginated<RecipeItem>>('/production/recipes/', { params: { product: pid, page_size: 200 } })
      .then((r) => setItems(r.data.results))
      .catch((e) => setError(apiErrorMessage(e)))
  }

  async function add() {
    setError(null)
    try {
      await api.post('/production/recipes/', { product: Number(productId), raw_material: Number(material), quantity_per_unit: qty })
      setMaterial('')
      setQty('')
      load(productId)
      push('Ingredient added to recipe.')
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not add the ingredient.'))
    }
  }

  async function remove(item: RecipeItem) {
    if (!window.confirm(`Remove ${item.raw_material_name} from this recipe?`)) return
    try {
      await api.delete(`/production/recipes/${item.id}/`)
      load(productId)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  const product = products.find((p) => String(p.id) === productId)

  return (
    <>
      <PageHeader
        title="Recipes"
        description="Raw materials needed to make one unit of each product. Plans and batches use these to calculate requirements."
        actions={<Link to="/production"><Button variant="outline">Back to production</Button></Link>}
      />
      {error && <div className="mb-4"><ErrorBox message={error} /></div>}
      <Card className="mb-6 p-5">
        <Field label="Product">
          <Select value={productId} onChange={(e) => load(e.target.value)}>
            <option value="">Select product</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
          </Select>
        </Field>
      </Card>

      {productId && (
        <Card>
          <div className="border-b border-stone-200 px-5 py-4 font-semibold text-stone-800">
            Ingredients per {product?.unit ?? 'unit'}
          </div>
          {!items ? <Spinner /> : items.length === 0 ? <EmptyState message="No ingredients yet." /> : (
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Material</th><th className="px-4 py-3 text-right">Quantity per {product?.unit}</th><th /></tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {items.map((i) => (
                  <tr key={i.id}>
                    <td className="px-4 py-3"><span className="font-mono text-xs">{i.raw_material_code}</span> {i.raw_material_name}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{Number(i.quantity_per_unit)} {i.raw_material_unit}</td>
                    <td className="px-4 py-3 text-right">
                      <button className="text-stone-500 hover:text-red-600" onClick={() => remove(i)} aria-label="Remove"><Trash2 className="h-4 w-4" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="grid gap-3 border-t border-stone-200 p-5 md:grid-cols-[2fr_1fr_auto] md:items-end">
            <Field label="Add ingredient">
              <Select value={material} onChange={(e) => setMaterial(e.target.value)}>
                <option value="">Select material</option>
                {materials.map((m) => <option key={m.id} value={m.id}>{m.code} · {m.name}</option>)}
              </Select>
            </Field>
            <Field label={`Quantity per ${product?.unit ?? 'unit'}`}><Input inputMode="decimal" value={qty} onChange={(e) => setQty(e.target.value)} /></Field>
            <Button onClick={add} disabled={!material || !(Number(qty) > 0)}>Add</Button>
          </div>
        </Card>
      )}
    </>
  )
}
