import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiErrorMessage } from '../../lib/api'
import { Badge, Button, Card, ErrorBox, PageHeader, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Supplier } from '../../types'

export function SupplierDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const push = useToast((s) => s.push)
  const [supplier, setSupplier] = useState<Supplier | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.get<Supplier>(`/suppliers/${id}/`).then((r) => setSupplier(r.data)).catch((e) => setError(apiErrorMessage(e)))
  }, [id])

  async function toggle() {
    if (!supplier) return
    const action = supplier.is_active ? 'deactivate' : 'activate'
    if (!window.confirm(`Are you sure you want to ${action} ${supplier.name}?`)) return
    try {
      const { data } = await api.post<Supplier>(`/suppliers/${supplier.id}/${action}/`)
      setSupplier(data)
      push(`Supplier ${action}d.`)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  if (error) return <ErrorBox message={error} />
  if (!supplier) return <Spinner />

  return (
    <>
      <PageHeader
        title={supplier.name}
        description={`${supplier.code} · ${supplier.state}`}
        actions={
          <>
            <Button variant="outline" onClick={() => navigate('/suppliers')}>Back</Button>
            <Link to={`/suppliers/${supplier.id}/edit`}><Button>Edit</Button></Link>
            <Button variant={supplier.is_active ? 'danger' : 'primary'} onClick={toggle}>
              {supplier.is_active ? 'Deactivate' : 'Activate'}
            </Button>
          </>
        }
      />
      <Card className="p-5">
        <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
          <Item label="Status"><Badge tone={supplier.is_active ? 'green' : 'stone'}>{supplier.is_active ? 'Active' : 'Inactive'}</Badge></Item>
          <Item label="GSTIN"><span className="font-mono">{supplier.gstin || '—'}</span></Item>
          <Item label="Contact person">{supplier.contact_person || '—'}</Item>
          <Item label="Mobile / email">{[supplier.mobile, supplier.email].filter(Boolean).join(' · ') || '—'}</Item>
          <Item label="Address"><span className="whitespace-pre-line">{supplier.address}</span></Item>
          <Item label="State / PIN">{supplier.state} · {supplier.pin_code}</Item>
          <Item label="Materials supplied">{supplier.supplied_materials || '—'}</Item>
          <Item label="Payment terms">{supplier.payment_terms_days ? `${supplier.payment_terms_days} days` : 'On delivery'}</Item>
        </dl>
      </Card>
    </>
  )
}

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-stone-500">{label}</dt>
      <dd className="mt-1 text-sm text-stone-800">{children}</dd>
    </div>
  )
}
