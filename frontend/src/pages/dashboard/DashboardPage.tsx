import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  ArrowRight,
  Calculator,
  Globe,
  Layers,
  RefreshCw,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { bondiqApi } from '../../api/endpoints'
import { YieldCurveChart } from '../../components/charts/YieldCurveChart'
import {
  Badge,
  EmptyState,
  ErrorState,
  MetricCard,
  PageHeader,
  Panel,
  SkeletonBlock,
  secondaryBtnClass,
} from '../../components/ui/Primitives'
import {
  getKnownBonds,
  getSessionValuations,
} from '../../features/session/workspaceStore'
import {
  formatCurrency,
  formatPercentFromDecimal,
  shortUuid,
} from '../../utils/format'

export function DashboardPage() {
  const navigate = useNavigate()
  const knownBonds = getKnownBonds()
  const sessionValuations = getSessionValuations()

  const curvesQuery = useQuery({
    queryKey: ['curves'],
    queryFn: ({ signal }) => bondiqApi.listCurves(undefined, signal),
  })
  const observationsQuery = useQuery({
    queryKey: ['market-data', 'observations'],
    queryFn: ({ signal }) => bondiqApi.listObservations(undefined, signal),
  })
  const spreadsQuery = useQuery({
    queryKey: ['credit-spreads'],
    queryFn: ({ signal }) => bondiqApi.listCreditSpreads(undefined, signal),
  })
  const sourcesQuery = useQuery({
    queryKey: ['market-data', 'sources'],
    queryFn: ({ signal }) => bondiqApi.listSources(signal),
  })

  const latestCurve = curvesQuery.data?.[0] ?? null
  const latestSource = sourcesQuery.data?.find((s) => s.source_id === latestCurve?.source_id)
  const isSynthetic = latestSource?.source_type === 'SYNTHETIC_DATASET'

  const handleRefresh = () => {
    curvesQuery.refetch()
    observationsQuery.refetch()
    spreadsQuery.refetch()
    sourcesQuery.refetch()
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Overview"
        description="Real-time operational snapshot of BondIQ's deterministic pricing engine, stored yield curves, and market-data infrastructure."
        badge={<Badge variant="teal">Institutional Analytics</Badge>}
        actions={
          <button type="button" onClick={handleRefresh} className={secondaryBtnClass}>
            <RefreshCw className="h-4 w-4" />
            Refresh Data
          </button>
        }
      />

      {/* Key Metrics (100% backed by real backend queries or session state) */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Stored Yield Curves"
          value={curvesQuery.isLoading ? '…' : String(curvesQuery.data?.length ?? 0)}
          subvalue={
            latestCurve
              ? `Latest: ${latestCurve.curve_name} (${latestCurve.valuation_date})`
              : 'No curves persisted yet'
          }
          tone="accent"
        />
        <MetricCard
          label="Market Observations"
          value={observationsQuery.isLoading ? '…' : String(observationsQuery.data?.length ?? 0)}
          subvalue={`${sourcesQuery.data?.length ?? 0} registered data sources`}
        />
        <MetricCard
          label="Credit Spreads"
          value={spreadsQuery.isLoading ? '…' : String(spreadsQuery.data?.length ?? 0)}
          subvalue="Z-Spread / I-Spread / G-Spread"
        />
        <MetricCard
          label="Session Bonds / Valuations"
          value={`${knownBonds.length} / ${sessionValuations.length}`}
          subvalue="Tracked in active browser session"
        />
      </div>

      {/* Quick Actions */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            title: 'Price a Bond',
            desc: 'Clean/dirty pricing, YTM solver & cashflows',
            icon: Calculator,
            to: '/pricing',
          },
          {
            title: 'Risk & Scenarios',
            desc: 'Duration, convexity, DV01 & yield shifts',
            icon: Activity,
            to: '/risk',
          },
          {
            title: 'Market Intelligence',
            desc: 'Yield curves, spreads & snapshot replay',
            icon: Globe,
            to: '/market',
          },
          {
            title: 'Batch Valuation',
            desc: 'Bulk deterministic pricing up to 1,000 bonds',
            icon: Layers,
            to: '/batch',
          },
        ].map((card) => {
          const Icon = card.icon
          return (
            <button
              key={card.to}
              type="button"
              onClick={() => navigate(card.to)}
              className="group flex flex-col justify-between rounded-lg border border-slate-800/90 bg-[#0f172a] p-4 text-left transition-colors hover:border-teal-500/40 hover:bg-[#131d33]"
            >
              <div className="flex items-center justify-between">
                <Icon className="h-5 w-5 text-teal-400" />
                <ArrowRight className="h-4 w-4 text-slate-500 transition-transform group-hover:translate-x-0.5 group-hover:text-teal-300" />
              </div>
              <div className="mt-3">
                <div className="text-sm font-semibold text-slate-100">{card.title}</div>
                <div className="mt-0.5 text-xs text-slate-400">{card.desc}</div>
              </div>
            </button>
          )
        })}
      </div>

      {/* Yield Curve & Recent Valuation Activity */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Panel
          title="Reference Yield Curve"
          subtitle={
            latestCurve
              ? `${latestCurve.curve_name} v${latestCurve.curve_version} · ${latestCurve.currency} · ${latestCurve.yield_semantics}`
              : 'Stored curve visualization'
          }
          actions={
            <div className="flex items-center gap-2">
              {isSynthetic ? <Badge variant="amber">SYNTHETIC DATASET</Badge> : null}
              <button
                type="button"
                onClick={() => navigate('/market')}
                className="text-xs font-medium text-teal-400 hover:text-teal-300"
              >
                Explore Curves →
              </button>
            </div>
          }
          className="lg:col-span-7"
        >
          {curvesQuery.isLoading ? (
            <SkeletonBlock className="h-64" />
          ) : curvesQuery.isError ? (
            <ErrorState
              message={curvesQuery.error.message}
              onRetry={() => curvesQuery.refetch()}
            />
          ) : latestCurve ? (
            <YieldCurveChart curve={latestCurve} height={270} />
          ) : (
            <EmptyState
              title="No stored yield curves"
              description="No yield curves exist in PostgreSQL yet. Open Market Intelligence to inspect observations or construct a reference curve."
              action={
                <button
                  type="button"
                  onClick={() => navigate('/market')}
                  className={secondaryBtnClass}
                >
                  Open Market Intelligence
                </button>
              }
            />
          )}
        </Panel>

        <Panel
          title="Recent Valuation Activity"
          subtitle="Executed market-aware valuations & replays from this session"
          actions={
            <button
              type="button"
              onClick={() => navigate('/history')}
              className="text-xs font-medium text-teal-400 hover:text-teal-300"
            >
              View History →
            </button>
          }
          className="lg:col-span-5"
        >
          {sessionValuations.length === 0 ? (
            <EmptyState
              title="No session valuations recorded"
              description="BondIQ's backend performs stateless valuations without a server-side history endpoint. Run a market valuation or snapshot replay to log it here."
              action={
                <button
                  type="button"
                  onClick={() => navigate('/market')}
                  className={secondaryBtnClass}
                >
                  Run Market Valuation
                </button>
              }
            />
          ) : (
            <div className="divide-y divide-slate-800/70 text-xs">
              {sessionValuations.slice(0, 5).map((item) => (
                <div key={item.id} className="flex items-center justify-between py-2.5">
                  <div>
                    <div className="font-medium text-slate-200">
                      {item.bondName ?? shortUuid(item.bondId)}
                    </div>
                    <div className="mt-0.5 text-slate-400">
                      {item.valuationDate} · {item.mode === 'historical_replay' ? 'Replay' : 'Market'}
                    </div>
                  </div>
                  <div className="text-right font-mono tabular-nums">
                    <div className="font-semibold text-teal-300">
                      {formatCurrency(item.cleanPrice, item.currency)}
                    </div>
                    <div className="text-slate-400">
                      {formatPercentFromDecimal(item.resolvedYield, 3)}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </div>
  )
}
