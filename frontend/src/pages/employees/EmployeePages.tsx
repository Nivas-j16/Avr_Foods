import { useCallback, useEffect, useMemo, useState } from 'react'
import { Download, Lock, Plus, Unlock } from 'lucide-react'
import { api, apiErrorMessage } from '../../lib/api'
import { downloadFile } from '../../lib/files'
import { formatDate } from '../../lib/format'
import { cn } from '../../lib/utils'
import { Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { useToast } from '../../store/toast'
import type { Paginated } from '../../types'

// ---------------------------------------------------------------- Types

interface Employee {
  id: number
  employee_code: string | null
  name: string
  phone: string
  email: string
  designation: string
  department: string
  department_label: string
  date_of_joining: string
  is_active: boolean
}

type Mark = 'P' | 'A' | 'H' | 'L' | 'HO' | 'WO'

interface SheetRow {
  id: number
  code: string | null
  name: string
  designation: string
  department: string
  is_active: boolean
  joined: string
  days: Record<string, Mark | null>
  summary: { present: number; absent: number; half_day: number; leave: number; holiday: number; week_off: number; worked_days: string; marked: number }
}

interface Sheet {
  year: number
  month: number
  month_name: string
  days_in_month: number
  locked: boolean
  locked_by: string | null
  today: string
  employees: SheetRow[]
}

const DEPARTMENTS: Record<string, string> = {
  PRODUCTION: 'Production',
  PACKING: 'Packing',
  DISPATCH: 'Dispatch / delivery',
  SALES: 'Sales',
  ACCOUNTS: 'Accounts',
  OFFICE: 'Office / admin',
  OTHER: 'Other',
}

const MARKS: { code: Mark; label: string; cls: string }[] = [
  { code: 'P', label: 'Present', cls: 'bg-emerald-100 text-emerald-800' },
  { code: 'A', label: 'Absent', cls: 'bg-red-100 text-red-700' },
  { code: 'H', label: 'Half day', cls: 'bg-amber-100 text-amber-800' },
  { code: 'L', label: 'Leave', cls: 'bg-sky-100 text-sky-800' },
  { code: 'HO', label: 'Holiday', cls: 'bg-stone-200 text-stone-700' },
  { code: 'WO', label: 'Week off', cls: 'bg-stone-200 text-stone-700' },
]
const MARK_CLASS = Object.fromEntries(MARKS.map((m) => [m.code, m.cls])) as Record<Mark, string>
const CYCLE: (Mark | null)[] = [null, 'P', 'A', 'H', 'L', 'HO', 'WO']

// ---------------------------------------------------------------- Employees

const blank = { name: '', phone: '', email: '', designation: '', department: 'PRODUCTION', date_of_joining: new Date().toISOString().slice(0, 10) }

export function EmployeeList() {
  const push = useToast((s) => s.push)
  const [data, setData] = useState<Paginated<Employee> | null>(null)
  const [search, setSearch] = useState('')
  const [department, setDepartment] = useState('')
  const [showArchived, setShowArchived] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState<typeof blank | null>(null)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const t = setTimeout(() => {
      api.get<Paginated<Employee>>('/employees/people/', {
        params: { search: search || undefined, department: department || undefined, is_active: showArchived ? undefined : true, page_size: 200 },
      })
        .then((r) => { setData(r.data); setError(null) })
        .catch((e) => setError(apiErrorMessage(e, 'Could not load employees.')))
    }, 250)
    return () => clearTimeout(t)
  }, [search, department, showArchived, refresh])

  function startAdd() {
    setEditingId(null)
    setForm({ ...blank })
    setFormError(null)
  }

  function startEdit(e: Employee) {
    setEditingId(e.id)
    setForm({ name: e.name, phone: e.phone, email: e.email, designation: e.designation, department: e.department, date_of_joining: e.date_of_joining })
    setFormError(null)
  }

  async function save() {
    if (!form) return
    if (!form.name.trim()) return setFormError('Enter the employee name.')
    if (form.phone && !/^\d{10}$/.test(form.phone)) return setFormError('Phone number must be 10 digits.')
    try {
      if (editingId) await api.patch(`/employees/people/${editingId}/`, form)
      else await api.post('/employees/people/', form)
      push(editingId ? 'Employee updated.' : 'Employee added.')
      setForm(null)
      setRefresh((n) => n + 1)
    } catch (e) {
      setFormError(apiErrorMessage(e, 'Could not save the employee.'))
    }
  }

  async function remove(e: Employee) {
    if (!window.confirm(`Delete ${e.name}? If they have attendance records they will be archived instead, so their history is kept.`)) return
    try {
      const { data: result } = await api.delete<{ detail: string }>(`/employees/people/${e.id}/`)
      push(result.detail, 'info')
      setRefresh((n) => n + 1)
    } catch (err) {
      push(apiErrorMessage(err), 'error')
    }
  }

  async function restore(e: Employee) {
    try {
      await api.post(`/employees/people/${e.id}/restore/`)
      push(`${e.name} restored.`)
      setRefresh((n) => n + 1)
    } catch (err) {
      push(apiErrorMessage(err), 'error')
    }
  }

  return (
    <>
      <PageHeader
        title="Employees"
        description="Staff whose attendance is tracked. They do not need a login account."
        actions={<Button onClick={startAdd}><Plus className="h-4 w-4" /> Add employee</Button>}
      />

      {form && (
        <Card className="mb-6 p-5">
          <h2 className="mb-4 font-semibold text-stone-800">{editingId ? 'Edit employee' : 'New employee'}</h2>
          {formError && <div className="mb-4"><ErrorBox message={formError} /></div>}
          <div className="grid gap-4 md:grid-cols-3">
            <Field label="Full name"><Input autoFocus value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label="Department">
              <Select value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                {Object.entries(DEPARTMENTS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            </Field>
            <Field label="Designation"><Input value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} placeholder="e.g. Grinder operator" /></Field>
            <Field label="Mobile"><Input inputMode="numeric" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
            <Field label="Email (optional)"><Input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            <Field label="Date of joining"><Input type="date" value={form.date_of_joining} onChange={(e) => setForm({ ...form, date_of_joining: e.target.value })} /></Field>
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <Button variant="outline" onClick={() => setForm(null)}>Cancel</Button>
            <Button onClick={save}>{editingId ? 'Save changes' : 'Add employee'}</Button>
          </div>
        </Card>
      )}

      <Card>
        <div className="grid gap-3 border-b border-stone-200 p-4 md:grid-cols-4">
          <Input className="md:col-span-2" placeholder="Search by name, code, mobile or designation" value={search} onChange={(e) => setSearch(e.target.value)} />
          <Select value={department} onChange={(e) => setDepartment(e.target.value)}>
            <option value="">All departments</option>
            {Object.entries(DEPARTMENTS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
          <label className="flex items-center gap-2 text-sm text-stone-700">
            <input type="checkbox" className="h-4 w-4 accent-forest" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
            Show archived
          </label>
        </div>
        {error && <div className="p-4"><ErrorBox message={error} /></div>}
        {!data && !error && <Spinner />}
        {data && data.results.length === 0 && <EmptyState message="No employees yet. Add your first employee." />}
        {data && data.results.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-stone-200 text-sm">
              <thead className="bg-stone-50 text-left text-xs uppercase tracking-wide text-stone-500">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Designation</th>
                  <th className="px-4 py-3">Mobile</th>
                  <th className="px-4 py-3">Joined</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 bg-white">
                {data.results.map((e) => (
                  <tr key={e.id} className={e.is_active ? '' : 'text-stone-400'}>
                    <td className="px-4 py-3 font-mono text-xs">{e.employee_code}</td>
                    <td className="px-4 py-3 font-medium">{e.name}</td>
                    <td className="px-4 py-3">{e.department_label}</td>
                    <td className="px-4 py-3">{e.designation || '—'}</td>
                    <td className="px-4 py-3">{e.phone || '—'}</td>
                    <td className="px-4 py-3">{formatDate(e.date_of_joining)}</td>
                    <td className="px-4 py-3"><Badge tone={e.is_active ? 'green' : 'stone'}>{e.is_active ? 'Active' : 'Archived'}</Badge></td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <Button variant="ghost" onClick={() => startEdit(e)}>Edit</Button>
                      {e.is_active
                        ? <Button variant="ghost" className="text-red-600" onClick={() => remove(e)}>Delete</Button>
                        : <Button variant="ghost" onClick={() => restore(e)}>Restore</Button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}

// ---------------------------------------------------------------- Attendance

function currentMonth() {
  return new Date().toISOString().slice(0, 7)
}

export function AttendancePage() {
  const push = useToast((s) => s.push)
  const [month, setMonth] = useState(currentMonth())
  const [department, setDepartment] = useState('')
  const [sheet, setSheet] = useState<Sheet | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState<string | null>(null)
  const [bulkDay, setBulkDay] = useState(new Date().getDate())

  const [year, monthNum] = month.split('-').map(Number)

  const load = useCallback(() => {
    api.get<Sheet>('/employees/attendance/month/', { params: { year, month: monthNum, department: department || undefined } })
      .then((r) => { setSheet(r.data); setError(null) })
      .catch((e) => setError(apiErrorMessage(e, 'Could not load attendance.')))
  }, [year, monthNum, department])

  useEffect(() => { load() }, [load])

  const dayList = useMemo(() => (sheet ? Array.from({ length: sheet.days_in_month }, (_, i) => i + 1) : []), [sheet])

  function iso(day: number) {
    return `${year}-${String(monthNum).padStart(2, '0')}-${String(day).padStart(2, '0')}`
  }

  function editable(row: SheetRow, day: number) {
    if (!sheet || sheet.locked) return false
    const d = iso(day)
    return d <= sheet.today && d >= row.joined
  }

  async function setMark(row: SheetRow, day: number, next: Mark | null) {
    if (!sheet) return
    const key = `${row.id}-${day}`
    setSaving(key)
    // Optimistic update so marking a whole row feels fast.
    setSheet({ ...sheet, employees: sheet.employees.map((e) => (e.id === row.id ? { ...e, days: { ...e.days, [String(day)]: next } } : e)) })
    try {
      await api.post('/employees/attendance/mark/', { date: iso(day), entries: [{ employee: row.id, status: next }] })
      load()
    } catch (e) {
      push(apiErrorMessage(e), 'error')
      load()
    } finally {
      setSaving(null)
    }
  }

  function cycle(row: SheetRow, day: number) {
    const current = row.days[String(day)] ?? null
    const next = CYCLE[(CYCLE.indexOf(current) + 1) % CYCLE.length]
    setMark(row, day, next)
  }

  async function markAllPresent() {
    if (!sheet) return
    const date = iso(bulkDay)
    const targets = sheet.employees.filter((r) => editable(r, bulkDay) && !r.days[String(bulkDay)])
    if (targets.length === 0) return push('Everyone already has a mark for that day.', 'info')
    if (!window.confirm(`Mark ${targets.length} unmarked employee(s) present on ${formatDate(date)}?`)) return
    try {
      await api.post('/employees/attendance/mark/', { date, entries: targets.map((r) => ({ employee: r.id, status: 'P' })) })
      push(`${targets.length} marked present.`)
      load()
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  async function toggleLock() {
    if (!sheet) return
    try {
      if (sheet.locked) {
        await api.delete('/employees/attendance/lock/', { data: { year, month: monthNum } })
        push('Month unlocked for editing.')
      } else {
        if (!window.confirm(`Lock ${sheet.month_name} ${year}? Attendance can no longer be changed until an administrator unlocks it.`)) return
        await api.post('/employees/attendance/lock/', { year, month: monthNum })
        push('Month locked.')
      }
      load()
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  async function exportAs(kind: 'xlsx' | 'pdf') {
    try {
      const q = new URLSearchParams({ year: String(year), month: String(monthNum), export: kind })
      if (department) q.set('department', department)
      await downloadFile(`/employees/attendance/export/?${q}`, `attendance_${month}.${kind}`)
    } catch (e) {
      push(apiErrorMessage(e), 'error')
    }
  }

  return (
    <>
      <PageHeader title="Attendance" description="Monthly attendance for every employee. Click a day to change it: blank → P → A → H → L → HO → WO." />

      <Card className="mb-4 grid gap-4 p-4 md:grid-cols-[auto_auto_1fr_auto]">
        <Field label="Month"><Input type="month" value={month} max={currentMonth()} onChange={(e) => e.target.value && setMonth(e.target.value)} /></Field>
        <Field label="Department">
          <Select value={department} onChange={(e) => setDepartment(e.target.value)}>
            <option value="">All departments</option>
            {Object.entries(DEPARTMENTS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        </Field>
        <div className="flex items-end gap-2">
          <Field label="Quick mark">
            <Select value={bulkDay} onChange={(e) => setBulkDay(Number(e.target.value))} disabled={!sheet || sheet.locked}>
              {dayList.filter((d) => sheet && iso(d) <= sheet.today).map((d) => <option key={d} value={d}>Day {d}</option>)}
            </Select>
          </Field>
          <Button variant="outline" onClick={markAllPresent} disabled={!sheet || sheet.locked}>Mark unmarked as present</Button>
        </div>
        <div className="flex items-end gap-2">
          <Button variant="outline" onClick={() => exportAs('xlsx')} disabled={!sheet}><Download className="h-4 w-4" /> Excel</Button>
          <Button variant="outline" onClick={() => exportAs('pdf')} disabled={!sheet}><Download className="h-4 w-4" /> PDF</Button>
          <Button variant={sheet?.locked ? 'outline' : 'primary'} onClick={toggleLock} disabled={!sheet}>
            {sheet?.locked ? <><Unlock className="h-4 w-4" /> Unlock</> : <><Lock className="h-4 w-4" /> Lock month</>}
          </Button>
        </div>
      </Card>

      <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
        {MARKS.map((m) => <span key={m.code} className={cn('rounded px-2 py-0.5 font-medium', m.cls)}>{m.code} {m.label}</span>)}
        <span className="text-stone-500">· Worked days = P + ½ H</span>
        {sheet?.locked && <Badge tone="red">Locked{sheet.locked_by ? ` by ${sheet.locked_by}` : ''}</Badge>}
      </div>

      {error && <ErrorBox message={error} />}
      {!sheet && !error && <Spinner />}
      {sheet && sheet.employees.length === 0 && <Card><EmptyState message="No employees for this month. Add employees first." /></Card>}
      {sheet && sheet.employees.length > 0 && (
        <Card className="overflow-x-auto">
          <table className="min-w-full border-collapse text-xs">
            <thead>
              <tr className="bg-forest text-cream">
                <th className="sticky left-0 z-10 bg-forest px-3 py-2 text-left">Employee</th>
                {dayList.map((d) => {
                  const wd = new Date(year, monthNum - 1, d).getDay()
                  return (
                    <th key={d} className={cn('w-8 px-0.5 py-1 text-center font-medium', wd === 0 && 'bg-forest-dark')}>
                      <div>{d}</div>
                      <div className="text-[10px] opacity-70">{'SMTWTFS'[wd]}</div>
                    </th>
                  )
                })}
                <th className="px-2 text-center">P</th>
                <th className="px-2 text-center">A</th>
                <th className="px-2 text-center">H</th>
                <th className="px-2 text-center">L</th>
                <th className="px-2 text-center">Worked</th>
              </tr>
            </thead>
            <tbody>
              {sheet.employees.map((row) => (
                <tr key={row.id} className="border-b border-stone-100">
                  <td className="sticky left-0 z-10 min-w-[180px] bg-white px-3 py-1.5">
                    <div className="font-medium text-stone-800">{row.name}{!row.is_active && <span className="ml-1 text-stone-400">(archived)</span>}</div>
                    <div className="text-[10px] text-stone-500">{row.code} · {row.department}</div>
                  </td>
                  {dayList.map((d) => {
                    const mark = row.days[String(d)]
                    const canEdit = editable(row, d)
                    const key = `${row.id}-${d}`
                    return (
                      <td key={d} className="p-0.5 text-center">
                        <button
                          type="button"
                          disabled={!canEdit || saving === key}
                          onClick={() => cycle(row, d)}
                          title={canEdit ? `${row.name}, ${formatDate(iso(d))}: click to change` : 'Not editable'}
                          className={cn(
                            'h-7 w-7 rounded text-[11px] font-semibold transition',
                            mark ? MARK_CLASS[mark] : 'bg-stone-50 text-stone-300',
                            canEdit ? 'hover:ring-2 hover:ring-forest/30' : 'cursor-not-allowed opacity-50',
                          )}
                        >
                          {mark ?? '·'}
                        </button>
                      </td>
                    )
                  })}
                  <td className="px-2 text-center font-semibold text-emerald-700">{row.summary.present}</td>
                  <td className="px-2 text-center font-semibold text-red-600">{row.summary.absent}</td>
                  <td className="px-2 text-center font-semibold text-amber-700">{row.summary.half_day}</td>
                  <td className="px-2 text-center font-semibold text-sky-700">{row.summary.leave}</td>
                  <td className="px-2 text-center font-semibold text-forest">{Number(row.summary.worked_days)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </>
  )
}
