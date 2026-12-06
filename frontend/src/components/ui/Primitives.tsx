import type { ReactNode } from 'react'
import { AlertTriangle, HelpCircle, Inbox, RefreshCw } from 'lucide-react'

export function PageHeader({
  title,
  description,
  actions,
  badge,
}: {
  title: string
  description: string
  actions?: ReactNode
  badge?: ReactNode
}) {
  return (
    <div className="mb-6 flex flex-col gap-4 border-b border-slate-800/80 pb-5 sm:flex-row sm:items-end sm:justify-between">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-semibold tracking-tight text-slate-100 sm:text-2xl">
            {title}
          </h1>
          {badge}
        </div>
        <p className="max-w-3xl text-sm text-slate-400">{description}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2.5">{actions}</div> : null}
    </div>
  )
}

export function Panel({
  title,
  subtitle,
  actions,
  children,
  className = '',
}: {
  title?: string
  subtitle?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section
      className={`min-w-0 rounded-lg border border-slate-800/90 bg-[#0f172a] shadow-sm ${className}`}
    >
      {title || actions ? (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 px-5 py-3.5">
          <div>
            {title ? <h2 className="text-sm font-semibold text-slate-100">{title}</h2> : null}
            {subtitle ? <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p> : null}
          </div>
          {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
        </div>
      ) : null}
      <div className="p-5">{children}</div>
    </section>
  )
}

export function MetricCard({
  label,
  value,
  subvalue,
  tooltip,
  tone = 'neutral',
  badge,
}: {
  label: string
  value: string
  subvalue?: string
  tooltip?: string
  tone?: 'neutral' | 'accent' | 'positive' | 'negative'
  badge?: ReactNode
}) {
  const toneClass =
    tone === 'accent'
      ? 'text-teal-300'
      : tone === 'positive'
        ? 'text-emerald-400'
        : tone === 'negative'
          ? 'text-rose-400'
          : 'text-slate-100'

  return (
    <div className="rounded-lg border border-slate-800/90 bg-[#0f172a] p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-slate-400">
          {label}
          {tooltip ? <InfoTooltip text={tooltip} /> : null}
        </span>
        {badge}
      </div>
      <div className={`mt-2 text-2xl font-semibold tracking-tight tabular-nums ${toneClass}`}>
        {value}
      </div>
      {subvalue ? <div className="mt-1 text-xs text-slate-400 tabular-nums">{subvalue}</div> : null}
    </div>
  )
}

export function Badge({
  children,
  variant = 'neutral',
}: {
  children: ReactNode
  variant?: 'neutral' | 'teal' | 'emerald' | 'amber' | 'rose'
}) {
  const styles: Record<NonNullable<typeof variant>, string> = {
    neutral: 'border-slate-700 bg-slate-800/70 text-slate-300',
    teal: 'border-teal-500/30 bg-teal-500/10 text-teal-300',
    emerald: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
    amber: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
    rose: 'border-rose-500/30 bg-rose-500/10 text-rose-300',
  }
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium tracking-wide ${styles[variant]}`}
    >
      {children}
    </span>
  )
}

export function InfoTooltip({ text }: { text: string }) {
  return (
    <span className="group relative inline-flex items-center">
      <button
        type="button"
        aria-label={text}
        className="rounded text-slate-500 hover:text-teal-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
      >
        <HelpCircle className="h-3.5 w-3.5" />
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-40 mb-2 hidden w-60 -translate-x-1/2 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-2 text-[11px] font-normal normal-case tracking-normal text-slate-200 shadow-lg group-hover:block group-focus-within:block"
      >
        {text}
      </span>
    </span>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-800 bg-slate-900/30 px-6 py-10 text-center">
      <Inbox className="h-8 w-8 text-slate-500" />
      <h3 className="mt-3 text-sm font-semibold text-slate-200">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-400">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  )
}

export function ErrorState({
  title = 'Request failed',
  message,
  onRetry,
}: {
  title?: string
  message: string
  onRetry?: () => void
}) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-lg border border-rose-500/30 bg-rose-950/20 p-4 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
        <div>
          <h3 className="text-sm font-semibold text-rose-200">{title}</h3>
          <p className="mt-0.5 text-xs text-rose-300/90">{message}</p>
        </div>
      </div>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      ) : null}
    </div>
  )
}

export function SkeletonBlock({ className = 'h-24 w-full' }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-slate-800/60 ${className}`} />
}

export const inputClass =
  'w-full rounded-md border border-slate-700/90 bg-[#0b1220] px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500'

export const labelClass = 'block text-xs font-medium text-slate-300 mb-1.5'

export const primaryBtnClass =
  'inline-flex items-center justify-center gap-2 rounded-md bg-teal-700 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-teal-600 disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-400'

export const secondaryBtnClass =
  'inline-flex items-center justify-center gap-2 rounded-md border border-slate-700 bg-slate-800/70 px-3.5 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-800 hover:border-slate-600 disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-400'
