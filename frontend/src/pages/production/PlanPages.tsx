import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { z } from 'zod'
import { api, apiErrorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Pagination, Select, Spinner, Textarea } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { AppUser, Paginated, Product } from '../../types'
import { PLAN_STATUS_LABEL, type ProductionPlan, type Requirement } from '../../types-phase3'

const PLAN_TONE: Record<string, 'stone' | 'amber' | 'green' | 'red' | 'maroon'> = {
  PLANNED: 'stone', IN_PROGRESS: 'amber', COMPLETED: 'green', CANCELLED: 'red',
}

export function PlanList() {
  const [data, setData] = useState<Paginated<ProductionPlan> | null>(null)
  const [page, setPage] = useState(1)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Paginated<ProductionPlan>>('/production/plans/', { params: { page } })
      .then((r) => setData(r.data))
      .catch((e) => setError(apiErrorMessage(e, 'Could not load plans.')))
  }, [page])

  return (
    <>
      <PageHeader
        title="Production plans"
        description="What to make, how much, and when. Batches are created from a plan."
        actions={<Link to="/production/plans/new"><Button><Plus className="h-4 w-4" /> New plan</Button></Link>}
      />
      {error && <ErrorBox message={error} />}
      {!data && !error && <Spinner />}
      {data && (
        <Card>
          {data.results.length === 0 ? <EmptyState message="No production plans yet." /> : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-stone-200 text-sm">
                <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                  <tr>
                    <th className="px-4 py-3">Plan</th>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3">Production date</th>
                    <th className="px-4 py-3 text-right">Planned</th>
                    <th className="px-4 py-3 text-right">Completed</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100 bg-white">
                  {data.results.map((p) => (
                    <tr key={p.id} className="hover:bg-cream/60">
                      <td className="px-4 py-3 font-mono text-xs"><Link to={`/production/plans/${p.id}`} className="text-forest hover:underline">{p.plan_number}</Link></td>
                      <td className="px-4 py-3">{p.product_name}</td>
                      <td className="px-4 py-3 text-stone-600">{formatDate(p.production_date)}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{Number(p.planned_qty)} {p.unit}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{Number(p.completed_qty)} {p.unit}</td>
                      <td className="px-4 py-3"><Badge tone={PLAN_TONE[p.status]}>{PLAN_STATUS_LABEL[p.status]}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination page={page} count={data.count} onChange={setPage} />
        </Card>
      )}
    </>
  )
}

const planSchema = z.object({
  product: z.string().min(1, 'Select a product'),
  planned_qty: z.string().refine((v) => Number(v) > 0, 'Planned quantity must be greater than 0'),
  production_date: z.string().min(1, 'Production date is required'),
  expected_completion_date: z.string(),
  assigned_to: z.string(),
  notes: z.string(),
})
type PlanForm = z.infer<typeof planSchema>

export function PlanFormPage() {
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [products, setProducts] = useState<Product[]>([])
  // Staff list needs the users module; without it the dropdown stays at "Unassigned".
  const [users, setUsers] = useState<AppUser[]>([])
  const [serverError, setServerError] = useState<string | null>(null)
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<PlanForm>({
    resolver: zodResolver(planSchema),
    defaultValues: { product: '', planned_qty: '', production_date: new Date().toISOString().slice(0, 10), expected_completion_date: '', assigned_to: '', notes: '' },
  })

  useEffect(() => {
    api.get<Paginated<Product>>('/products/', { params: { is_active: true, page_size: 200 } }).then((r) => setProducts(r.data.results)).catch(() => {})
    api.get<Paginated<AppUser>>('/users/', { params: { is_active: true, page_size: 200 } }).then((r) => setUsers(r.data.results)).catch(() => {})
  }, [])

  async function onSubmit(v: PlanForm) {
    setServerError(null)
    try {
      const { data } = await api.post<ProductionPlan>('/production/plans/', {
        product: Number(v.product),
        planned_qty: v.planned_qty,
        production_date: v.production_date,
        expected_completion_date: v.expected_completion_date || null,
        assigned_to: v.assigned_to ? Number(v.assigned_to) : null,
        notes: v.notes,
      })
      push(`Plan ${data.plan_number} created.`)
      navigate(`/production/plans/${data.id}`)
    } catch (e) {
      setServerError(apiErrorMessage(e, 'Could not create the plan.'))
    }
  }

  return (
    <>
      <PageHeader title="New production plan" actions={<Link to="/production/plans"><Button variant="outline">Cancel</Button></Link>} />
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {serverError && <ErrorBox message={serverError} />}
        <Card className="grid gap-5 p-6 md:grid-cols-2">
          <Field label="Product" error={errors.product?.message}>
            <Select {...register('product')}>
              <option value="">Select product</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}
            </Select>
          </Field>
          <Field label="Planned quantity" error={errors.planned_qty?.message} hint="In the product's unit, e.g. KG"><Input inputMode="decimal" {...register('planned_qty')} /></Field>
          <Field label="Production date" error={errors.production_date?.message}><Input type="date" {...register('production_date')} /></Field>
          <Field label="Expected completion"><Input type="date" {...register('expected_completion_date')} /></Field>
          <Field label="Assigned to">
            <Select {...register('assigned_to')}>
              <option value="">Unassigned</option>
              {users.map((u) => <option key={u.id} value={u.id}>{u.username}</option>)}
            </Select>
          </Field>
          <div className="md:col-span-2"><Field label="Notes"><Textarea {...register('notes')} /></Field></div>
        </Card>
        <div className="flex justify-end"><Button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Create plan'}</Button></div>
      </form>
    </>
  )
}

export function PlanDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [plan, setPlan] = useState<ProductionPlan | null>(null)
  const [req, setReq] = useState<Requirement | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<ProductionPlan>(`/production/plans/${id}/`).then((r) => setPlan(r.data)).catch((e) => setError(apiErrorMessage(e)))
    api.get<Requirement>(`/production/plans/${id}/requirements/`).then((r) => setReq(r.data)).catch(() => {})
  }, [id])

  async function cancel() {
    if (!plan || !window.confirm('Cancel this production plan?')) return
    try {
      const { data } = await api.post<ProductionPlan>(`/production/plans/${plan.id}/cancel/`)
      setPlan(data)
      push('Plan cancelled.')
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!plan) return <Spinner />

  return (
    <>
      <PageHeader
        title={plan.plan_number ?? 'Plan'}
        description={`${plan.product_sku} · ${plan.product_name}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/production/plans')}>Back</Button>
            {plan.status !== 'CANCELLED' && plan.status !== 'COMPLETED' && (
              <Link to={`/production/batches/new?plan=${plan.id}`}><Button>New batch for this plan</Button></Link>
            )}
            {plan.status === 'PLANNED' && <Button variant="danger" onClick={cancel}>Cancel plan</Button>}
          </>
        }
      />
      <div className="mb-6 flex flex-wrap gap-4 text-sm">
        <Badge tone={PLAN_TONE[plan.status]}>{PLAN_STATUS_LABEL[plan.status]}</Badge>
        <span className="text-stone-600">Planned {Number(plan.planned_qty)} {plan.unit}</span>
        <span className="text-stone-600">Completed {Number(plan.completed_qty)} {plan.unit}</span>
        <span className="text-stone-600">Production date {formatDate(plan.production_date)}</span>
        <span className="text-stone-600">Batches {plan.batch_count}</span>
      </div>

      <Card>
        <div className="border-b border-stone-200 px-5 py-4">
          <h2 className="font-semibold text-stone-800">Raw materials required</h2>
          <p className="text-xs text-stone-500">Calculated from the product's recipe and current stock in the main warehouse.</p>
        </div>
        {!req ? <Spinner /> : req.lines.length === 0 ? (
          <EmptyState message="This product has no recipe yet. Add one under Production → Recipes." />
        ) : (
          <>
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr><th className="px-4 py-3">Material</th><th className="px-4 py-3 text-right">Required</th><th className="px-4 py-3 text-right">Available</th><th className="px-4 py-3 text-right">Shortage</th></tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {req.lines.map((l) => (
                  <tr key={l.raw_material}>
                    <td className="px-4 py-2"><span className="font-mono text-xs">{l.code}</span> {l.name}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(l.required)} {l.unit}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{Number(l.available)} {l.unit}</td>
                    <td className={`px-4 py-2 text-right tabular-nums ${Number(l.shortage) > 0 ? 'font-semibold text-red-600' : 'text-stone-500'}`}>{Number(l.shortage)} {l.unit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="px-5 py-3 text-sm">
              {req.can_start ? <span className="text-emerald-700">Enough stock to start a batch.</span> : <span className="text-red-600">Stock is short for this plan. Add raw material stock with a stock adjustment first.</span>}
            </div>
          </>
        )}
      </Card>
    </>
  )
}
