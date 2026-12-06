import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  Calculator,
  ChevronLeft,
  ChevronRight,
  Globe,
  History,
  Layers,
  LayoutDashboard,
  Menu,
  X,
} from 'lucide-react'
import { NavLink, useLocation } from 'react-router-dom'
import { bondiqApi } from '../../api/endpoints'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/pricing', label: 'Bond Pricing', icon: Calculator },
  { to: '/risk', label: 'Risk Laboratory', icon: Activity },
  { to: '/market', label: 'Market Intelligence', icon: Globe },
  { to: '/batch', label: 'Batch Valuation', icon: Layers },
  { to: '/history', label: 'Valuation History', icon: History },
]

function BondIQMark({ collapsed }: { collapsed: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-teal-500/40 bg-teal-500/10 text-teal-300">
        <span className="font-mono text-xs font-bold tracking-tighter">BQ</span>
      </div>
      {!collapsed ? (
        <div className="leading-none">
          <div className="text-sm font-semibold tracking-tight text-slate-100">BondIQ</div>
          <div className="mt-0.5 text-[10px] font-medium uppercase tracking-widest text-teal-400/90">
            Fixed Income
          </div>
        </div>
      ) : null}
    </div>
  )
}

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const openMenuBtnRef = useRef<HTMLButtonElement | null>(null)
  const closeMenuBtnRef = useRef<HTMLButtonElement | null>(null)
  const wasMobileOpenRef = useRef(false)
  const location = useLocation()

  useEffect(() => {
    if (mobileOpen) {
      wasMobileOpenRef.current = true
      closeMenuBtnRef.current?.focus()
      const handleKeyDown = (e: KeyboardEvent) => {
        if (e.key === 'Escape') {
          setMobileOpen(false)
        }
      }
      window.addEventListener('keydown', handleKeyDown)
      return () => window.removeEventListener('keydown', handleKeyDown)
    }
    if (wasMobileOpenRef.current) {
      wasMobileOpenRef.current = false
      openMenuBtnRef.current?.focus()
    }
    return undefined
  }, [mobileOpen])

  const readinessQuery = useQuery({
    queryKey: ['health', 'ready'],
    queryFn: ({ signal }) => bondiqApi.getReadiness(signal),
    refetchInterval: 30000,
    retry: 1,
  })

  const currentNav = NAV_ITEMS.find((item) =>
    item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to),
  )

  const renderLinks = (isCollapsed: boolean, onNavigate?: () => void) => (
    <nav aria-label="Main navigation" className="flex-1 space-y-1 px-2.5 py-4">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? 'border border-teal-500/30 bg-teal-500/10 text-teal-300'
                  : 'border border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {!isCollapsed ? <span className="truncate">{item.label}</span> : null}
          </NavLink>
        )
      })}
    </nav>
  )

  const isHealthy = readinessQuery.data?.status === 'ready'

  return (
    <div className="flex min-h-screen bg-[#090e1a] text-slate-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden shrink-0 flex-col border-r border-slate-800/90 bg-[#0b1120] transition-all duration-150 lg:flex ${
          collapsed ? 'w-16' : 'w-60'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-slate-800/90 px-3.5">
          <BondIQMark collapsed={collapsed} />
          <button
            type="button"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((c) => !c)}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>
        {renderLinks(collapsed)}
        {!collapsed ? (
          <div className="border-t border-slate-800/90 px-4 py-3 text-[11px] text-slate-400">
            <div>Deterministic Engine v0.1.0</div>
            <div className="mt-0.5 text-slate-400">M1–M8 Backend-Authoritative</div>
          </div>
        ) : null}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
            className="relative z-10 flex w-64 flex-col border-r border-slate-800 bg-[#0b1120]"
          >
            <div className="flex h-14 items-center justify-between border-b border-slate-800 px-4">
              <BondIQMark collapsed={false} />
              <button
                ref={closeMenuBtnRef}
                type="button"
                aria-label="Close navigation menu"
                onClick={() => setMobileOpen(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-400"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderLinks(false, () => setMobileOpen(false))}
          </aside>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-800/90 bg-[#0b1120]/90 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              ref={openMenuBtnRef}
              type="button"
              aria-label="Open navigation menu"
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen(true)}
              className="rounded p-1.5 text-slate-400 hover:bg-slate-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <span className="font-medium text-slate-300">BondIQ</span>
              <span>/</span>
              <span className="text-slate-100">{currentNav?.label ?? 'Workspace'}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div
              title={
                readinessQuery.isError
                  ? 'Backend unreachable'
                  : `PostgreSQL: ${readinessQuery.data?.database ?? 'checking'}`
              }
              className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                readinessQuery.isLoading
                  ? 'border-slate-700 bg-slate-800/60 text-slate-400'
                  : isHealthy
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                    : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  readinessQuery.isLoading
                    ? 'bg-slate-400'
                    : isHealthy
                      ? 'bg-emerald-400'
                      : 'bg-rose-400'
                }`}
              />
              <span className="hidden sm:inline">
                {readinessQuery.isLoading
                  ? 'Checking API'
                  : isHealthy
                    ? 'API + PostgreSQL Ready'
                    : 'API Offline'}
              </span>
              <span className="sm:hidden">{isHealthy ? 'Ready' : 'Offline'}</span>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  )
}
