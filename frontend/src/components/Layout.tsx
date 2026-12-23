import { useState } from 'react'
import {
  BarChart3,
  Boxes,
  CalendarCheck,
  Contact,
  Building2,
  ClipboardList,
  Factory,
  LayoutDashboard,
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
import { NavLink, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { cn } from '../lib/utils'
import { useAuthStore } from '../store/auth'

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
    <div className="flex h-full flex-col bg-maroon text-cream">
      <div className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
        <img src="/avr-logo-180.png" alt="AVR Foods logo" className="h-11 w-11 shrink-0 rounded-full bg-white" />
        <div>
          <div className="text-base font-semibold leading-tight">AVR Foods</div>
          <div className="text-xs text-cream/70">ERP</div>
        </div>
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {navGroups.map((group, i) => (
          <div key={i}>
            {group.title && (
              <div className="mb-1 px-3 text-[11px] font-semibold uppercase tracking-wider text-cream/50">{group.title}</div>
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
                        'flex items-center gap-3 rounded-md px-3 py-2 text-sm transition',
                        isActive ? 'bg-cream text-maroon font-medium' : 'text-cream/80 hover:bg-white/10 hover:text-cream',
                      )
                    }
                  >
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </div>
  )
}

export function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const user = useAuthStore((s) => s.user)
  const refreshToken = useAuthStore((s) => s.refreshToken)
  const logout = useAuthStore((s) => s.logout)
  const navigate = useNavigate()

  async function handleLogout() {
    try {
      if (refreshToken) await api.post('/auth/logout/', { refresh: refreshToken })
    } finally {
      logout()
      navigate('/login', { replace: true })
    }
  }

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
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-stone-200 bg-white px-4 md:px-8">
          <button
            className="rounded-md p-2 text-maroon hover:bg-cream md:hidden"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <div className="hidden text-sm text-stone-500 md:block">Manufacturing · Inventory · Billing</div>
          <div className="flex items-center gap-4">
            <div className="text-right">
              <div className="text-sm font-medium text-stone-800">{user?.full_name}</div>
              <div className="text-xs text-stone-500">{user?.role?.name ?? 'No role'}</div>
            </div>
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-maroon/10 text-sm font-semibold text-maroon">
              {(user?.full_name ?? '?').charAt(0).toUpperCase()}
            </div>
            <button
              onClick={handleLogout}
              className="rounded-md p-2 text-stone-500 hover:bg-stone-100 hover:text-maroon"
              title="Log out"
              aria-label="Log out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>
        <main className="flex-1 px-4 py-6 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
