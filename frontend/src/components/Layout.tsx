import { useEffect, useRef, useState } from 'react'
import {
  BarChart3,
  Bell,
  Boxes,
  CalendarCheck,
  CalendarDays,
  ChevronDown,
  Contact,
  Building2,
  ClipboardList,
  Factory,
  House,
  LayoutDashboard,
  Leaf,
  LogOut,
  Menu,
  Package,
  Receipt,
  Settings,
  ShoppingCart,
  Truck,
  UserCog,
  Users,
  Wallet,
  Warehouse,
  X,
} from 'lucide-react'
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { cn } from '../lib/utils'
import { useAuthStore } from '../store/auth'
import type { DashboardSummary } from '../types'

const navGroups = [
  {
    items: [{ to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true }],
  },
  {
    title: 'Masters',
    items: [
      { to: '/products', label: 'Products', icon: Package },
      { to: '/customers', label: 'Customers', icon: Building2 },
      { to: '/suppliers', label: 'Suppliers', icon: Users },
    ],
  },
  {
    title: 'Sales & Purchase',
    items: [
      { to: '/orders', label: 'Orders', icon: ShoppingCart },
      { to: '/purchases', label: 'Purchases', icon: ClipboardList },
      { to: '/dispatch', label: 'Dispatch', icon: Truck },
      { to: '/billing', label: 'Billing', icon: Receipt },
      { to: '/payments', label: 'Payments', icon: Wallet },
    ],
  },
  {
    title: 'Manufacturing',
    items: [
      { to: '/production', label: 'Production', icon: Factory },
      { to: '/raw-materials', label: 'Raw Materials', icon: Boxes },
      { to: '/inventory', label: 'Inventory', icon: Warehouse },
    ],
  },
  {
    title: 'People',
    items: [
      { to: '/employees', label: 'Employees', icon: Contact },
      { to: '/attendance', label: 'Attendance', icon: CalendarCheck },
    ],
  },
  {
    title: 'Admin',
    items: [
      { to: '/reports', label: 'Reports', icon: BarChart3 },
      { to: '/users', label: 'Users', icon: UserCog },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
]

export function ProtectedRoute() {
  const accessToken = useAuthStore((s) => s.accessToken)
  const location = useLocation()
  if (!accessToken) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Outlet />
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="relative flex h-full flex-col overflow-hidden bg-gradient-to-b from-forest-dark via-forest to-forest-dark text-white">
      <div className="flex items-center gap-3 px-5 pb-4 pt-5">
        <img src="/avr-logo-180.png" alt="AVR Foods logo" className="h-14 w-14 shrink-0 rounded-full bg-white p-0.5 shadow-md" />
        <div>
          <div className="text-xl font-bold leading-tight">AVR Foods</div>
          <div className="text-sm text-white/75">ERP</div>
        </div>
      </div>
      <nav className="relative z-10 flex-1 space-y-4 overflow-y-auto px-3 pb-24 pt-2">
        {navGroups.map((group, i) => (
          <div key={i}>
            {group.title && (
              <div className="mb-1 px-3 text-[11px] font-semibold uppercase tracking-wider text-white/60">{group.title}</div>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={'end' in item && item.end}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition',
                        isActive
                          ? 'bg-leaf font-semibold text-forest-dark shadow-sm'
                          : 'text-white/85 hover:bg-white/10 hover:text-white',
                      )
                    }
                  >
                    <item.icon className="h-[18px] w-[18px]" />
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      {/* Decorative leaves, as in the brand mockup. */}
      <div aria-hidden className="pointer-events-none absolute -bottom-4 right-0 text-emerald-400/25">
        <Leaf className="absolute bottom-10 right-10 h-20 w-20 -rotate-12" strokeWidth={1.2} />
        <Leaf className="absolute bottom-0 right-0 h-28 w-28 rotate-[24deg]" strokeWidth={1.2} />
      </div>
    </div>
  )
}

function UserMenu({ onLogout }: { onLogout: () => void }) {
  const user = useAuthStore((s) => s.user)
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])

  const name = user?.full_name || 'User'
  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-forest-mist"
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-forest text-sm font-semibold text-white">
          {name.charAt(0).toUpperCase()}
        </span>
        <span className="hidden max-w-[160px] truncate text-sm font-semibold text-stone-800 sm:block">{name}</span>
        <ChevronDown className="h-4 w-4 text-stone-500" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 mt-2 w-56 rounded-xl border border-[#EFE6D2] bg-ivory p-2 shadow-lg">
          <div className="border-b border-[#EFE6D2] px-3 pb-2 pt-1">
            <div className="truncate text-sm font-semibold text-stone-800">{name}</div>
            <div className="truncate text-xs text-stone-500">{user?.role?.name ?? 'No role'}</div>
          </div>
          <button
            role="menuitem"
            onClick={onLogout}
            className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-stone-700 hover:bg-forest-mist hover:text-forest-dark"
          >
            <LogOut className="h-4 w-4" /> Log out
          </button>
        </div>
      )}
    </div>
  )
}

export function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [alerts, setAlerts] = useState(0)
  const refreshToken = useAuthStore((s) => s.refreshToken)
  const logout = useAuthStore((s) => s.logout)
  const navigate = useNavigate()
  const location = useLocation()

  // Bell badge: low-stock and expiring-batch alerts. Silently hidden for roles without dashboard access.
  useEffect(() => {
    api
      .get<DashboardSummary>('/dashboard/summary/')
      .then((r) => setAlerts(r.data.low_stock_items + r.data.expiring_batches))
      .catch(() => setAlerts(0))
  }, [location.pathname])

  async function handleLogout() {
    try {
      if (refreshToken) await api.post('/auth/logout/', { refresh: refreshToken })
    } finally {
      logout()
      navigate('/login', { replace: true })
    }
  }

  const today = new Date().toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })

  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 md:block">
        <Sidebar />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative h-full w-64">
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-h-screen w-full flex-col md:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-forest/10 bg-cream/90 px-4 backdrop-blur md:px-8">
          <button
            className="rounded-md p-2 text-forest hover:bg-forest-mist md:hidden"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <div className="hidden items-center gap-3 text-sm text-stone-700 md:flex">
            <Link to="/" className="text-forest hover:text-forest-dark" aria-label="Dashboard">
              <House className="h-5 w-5" />
            </Link>
            Manufacturing · Inventory · Billing
          </div>
          <div className="flex items-center gap-3 md:gap-5">
            <div className="hidden items-center gap-2 text-sm text-stone-700 lg:flex">
              <CalendarDays className="h-5 w-5 text-forest" />
              {today}
            </div>
            <span className="hidden h-7 w-px bg-stone-300 lg:block" />
            <Link
              to="/inventory"
              className="relative rounded-full p-2 text-forest hover:bg-forest-mist"
              aria-label={alerts ? `${alerts} stock alerts` : 'No stock alerts'}
              title={alerts ? `${alerts} stock alert(s): low or expiring` : 'No stock alerts'}
            >
              <Bell className="h-5 w-5" />
              {alerts > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">
                  {alerts > 99 ? '99+' : alerts}
                </span>
              )}
            </Link>
            <UserMenu onLogout={handleLogout} />
          </div>
        </header>
        <main className="flex-1 px-4 py-6 md:px-8">
          <Outlet />
        </main>
        <footer className="px-4 pb-5 text-xs text-stone-500 md:px-8">© {new Date().getFullYear()} AVR Foods. All rights reserved.</footer>
      </div>
    </div>
  )
}
