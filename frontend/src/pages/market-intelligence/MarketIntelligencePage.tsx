import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Camera, GitCompare, History, Play, RefreshCw, Search } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { bondiqApi } from '../../api/endpoints'
import type {
  BondResponse,
  InterpolationMethod,
  MarketAwareValuationResponse,
  MarketDataSnapshotResponse,
  MarketPriceComparisonResponse,
  ObservedPriceBasis,
  ResolvedMarketYieldResponse,
} from '../../api/types'
import { YieldCurveChart } from '../../components/charts/YieldCurveChart'
import { useToast } from '../../components/feedback/toastContext'
import {
  Badge,
  EmptyState,
  ErrorState,
  MetricCard,
  PageHeader,
  Panel,
  SkeletonBlock,
  inputClass,
  labelClass,
  primaryBtnClass,
  secondaryBtnClass,
} from '../../components/ui/Primitives'
import {
  getKnownBonds,
  getKnownSnapshotIds,
  recordSessionValuation,
  saveKnownBond,
  saveKnownSnapshotId,
} from '../../features/session/workspaceStore'
import {
  formatBps,
  formatCurrency,
  formatDecimal,
  formatPercentFromDecimal,
  shortUuid,
} from '../../utils/format'

export function MarketIntelligencePage() {
  const [searchParams] = useSearchParams()
  const { pushToast } = useToast()

  const [tab, setTab] = useState<'curves' | 'observations' | 'valuation'>(
    searchParams.get('bondId') || searchParams.get('snapshotId') ? 'valuation' : 'curves',
  )
  const [knownBonds, setKnownBonds] = useState<BondResponse[]>(() => getKnownBonds())
  const [knownSnapshotIds, setKnownSnapshotIds] = useState<string[]>(() => getKnownSnapshotIds())

  const [selectedCurveId, setSelectedCurveId] = useState<string>('')
  const [interpTenor, setInterpTenor] = useState<string>('5.0')
  const [interpMethod, setInterpMethod] = useState<InterpolationMethod>('LINEAR')
  const [allowExtrapolation, setAllowExtrapolation] = useState<boolean>(false)

  const [obsCurrencyFilter, setObsCurrencyFilter] = useState<string>('')
  const [obsQualityFilter, setObsQualityFilter] = useState<string>('')

  const [bondId, setBondId] = useState<string>(
    searchParams.get('bondId') || knownBonds[0]?.bond_id || '',
  )
  const [snapshotId, setSnapshotId] = useState<string>(
    searchParams.get('snapshotId') || knownSnapshotIds[0] || '',
  )
  const [snapshotLookupId, setSnapshotLookupId] = useState<string>('')
  const [loadedSnapshot, setLoadedSnapshot] = useState<MarketDataSnapshotResponse | null>(null)
  const [valuationDate, setValuationDate] = useState<string>(
    searchParams.get('valuationDate') || '2024-06-10',
  )
  const [settlementDate, setSettlementDate] = useState<string>(
    searchParams.get('settlement') || '2024-06-10',
  )
  const [spreadId, setSpreadId] = useState<string>('')
  const [observedPrice, setObservedPrice] = useState<string>('101.25')
  const [observedCurrency, setObservedCurrency] = useState<string>('USD')
  const [priceBasis, setPriceBasis] = useState<ObservedPriceBasis>('CLEAN')

  const [resolvedYield, setResolvedYield] = useState<ResolvedMarketYieldResponse | null>(null)
  const [valuationRes, setValuationRes] = useState<MarketAwareValuationResponse | null>(null)
  const [comparisonRes, setComparisonRes] = useState<MarketPriceComparisonResponse | null>(null)
  const [valError, setValError] = useState<string | null>(null)

  const sourcesQuery = useQuery({
    queryKey: ['market-data', 'sources'],
    queryFn: ({ signal }) => bondiqApi.listSources(signal),
  })
  const curvesQuery = useQuery({
    queryKey: ['curves'],
    queryFn: ({ signal }) => bondiqApi.listCurves(undefined, signal),
  })
  const observationsQuery = useQuery({
    queryKey: ['market-data', 'observations', obsCurrencyFilter, obsQualityFilter],
    queryFn: ({ signal }) =>
      bondiqApi.listObservations(
        {
          currency: obsCurrencyFilter || undefined,
          quality_status: obsQualityFilter || undefined,
        },
        signal,
      ),
  })
  const spreadsQuery = useQuery({
    queryKey: ['credit-spreads'],
    queryFn: ({ signal }) => bondiqApi.listCreditSpreads(undefined, signal),
  })

  const curves = curvesQuery.data ?? []
  const activeCurve =
    curves.find((c) => c.curve_id === selectedCurveId) ?? curves[0] ?? null

  const sourcesById = useMemo(() => {
    const map = new Map<string, string>()
    for (const s of sourcesQuery.data ?? []) {
      map.set(s.source_id, `${s.source_name} (${s.source_type})`)
    }
    return map
  }, [sourcesQuery.data])

  const interpQuery = useQuery({
    queryKey: [
      'curve-interp',
      activeCurve?.curve_id,
      interpTenor,
      interpMethod,
      allowExtrapolation,
    ],
    queryFn: ({ signal }) =>
      bondiqApi.interpolateCurve(
        activeCurve!.curve_id,
        interpTenor,
        interpMethod,
        allowExtrapolation,
        signal,
      ),
    enabled: Boolean(activeCurve && interpTenor && Number(interpTenor) > 0),
    retry: false,
  })

  const createSnapshotMutation = useMutation({
    mutationFn: async () => {
      if (!activeCurve) throw new Error('Select a yield curve first')
      const obsIds = activeCurve.nodes.map((n) => n.observation_id)
      return bondiqApi.createSnapshot({
        valuation_date: activeCurve.valuation_date,
        curve_ids: [activeCurve.curve_id],
        observation_ids: obsIds,
      })
    },
    onSuccess: (snap) => {
      setLoadedSnapshot(snap)
      setSnapshotId(snap.snapshot_id)
      setValuationDate(snap.valuation_date)
      setKnownSnapshotIds(saveKnownSnapshotId(snap.snapshot_id))
      pushToast({
        type: 'success',
        title: 'Immutable snapshot created',
        message: shortUuid(snap.snapshot_id),
      })
    },
    onError: (err) => {
      pushToast({
        type: 'error',
        title: 'Snapshot creation failed',
        message: err instanceof Error ? err.message : 'Unable to create snapshot',
      })
    },
  })

  const handleLoadSnapshot = async () => {
    const id = snapshotLookupId.trim()
    if (!id) return
    try {
      const snap = await bondiqApi.getSnapshot(id)
      setLoadedSnapshot(snap)
      setSnapshotId(snap.snapshot_id)
      setValuationDate(snap.valuation_date)
      setKnownSnapshotIds(saveKnownSnapshotId(snap.snapshot_id))
      setSnapshotLookupId('')
      pushToast({ type: 'success', title: 'Snapshot loaded', message: snap.valuation_date })
    } catch (err) {
      pushToast({
        type: 'error',
        title: 'Snapshot lookup failed',
        message: err instanceof Error ? err.message : 'Snapshot not found',
      })
    }
  }

  const resolveMutation = useMutation({
    mutationFn: bondiqApi.resolveYield,
    onSuccess: (res) => {
      setResolvedYield(res)
      setValError(null)
      pushToast({
        type: 'success',
        title: 'Market yield resolved',
        message: formatPercentFromDecimal(res.resolved_market_yield, 4),
      })
    },
    onError: (err) => setValError(err instanceof Error ? err.message : 'Resolve yield failed'),
  })

  const valueMutation = useMutation({
    mutationFn: bondiqApi.valueBondFromMarket,
    onSuccess: (res) => {
      setValuationRes(res)
      setValError(null)
      const bondName = knownBonds.find((b) => b.bond_id === res.bond_id)?.name
      recordSessionValuation('market_valuation', res, bondName)
      pushToast({
        type: 'success',
        title: 'Market valuation complete',
        message: `Clean ${formatCurrency(res.clean_price, res.currency)}`,
      })
    },
    onError: (err) => setValError(err instanceof Error ? err.message : 'Market valuation failed'),
  })

  const replayMutation = useMutation({
    mutationFn: bondiqApi.replayHistoricalValuation,
    onSuccess: (res) => {
      setValuationRes(res)
      setValError(null)
      const bondName = knownBonds.find((b) => b.bond_id === res.bond_id)?.name
      recordSessionValuation('historical_replay', res, bondName)
      pushToast({
        type: 'success',
        title: 'Historical snapshot replayed',
        message: `Snapshot ${shortUuid(res.snapshot_id)}`,
      })
    },
    onError: (err) => setValError(err instanceof Error ? err.message : 'Replay failed'),
  })

  const compareMutation = useMutation({
    mutationFn: bondiqApi.compareMarketValuation,
    onSuccess: (res) => {
      setComparisonRes(res)
      setValError(null)
      pushToast({
        type: 'success',
        title: 'Price comparison complete',
        message: `Diff ${formatDecimal(res.price_difference, 4)} (${formatDecimal(res.percentage_difference, 2)}%)`,
      })
    },
    onError: (err) => setValError(err instanceof Error ? err.message : 'Comparison failed'),
  })

  const ensureBondInSession = async (id: string) => {
    if (!id || knownBonds.some((b) => b.bond_id === id)) return
    try {
      const b = await bondiqApi.getBond(id)
      setKnownBonds(saveKnownBond(b))
    } catch {
      // Backend valuation will report 404 if invalid
    }
  }

  const basePayload = () => ({
    bond_id: bondId.trim(),
    settlement_date: settlementDate,
    valuation_date: valuationDate,
    snapshot_id: snapshotId.trim() || null,
    spread_id: spreadId.trim() || null,
    interpolation_method: interpMethod,
    allow_extrapolation: allowExtrapolation,
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Market Intelligence & Valuation"
        description="Explore versioned yield curves, normalized market observations, credit spreads, immutable snapshots, and M5 market-aware valuation & historical replay."
        badge={<Badge variant="teal">M4 + M5 Market Layer</Badge>}
        actions={
          <button
            type="button"
            onClick={() => {
              curvesQuery.refetch()
              observationsQuery.refetch()
              spreadsQuery.refetch()
            }}
            className={secondaryBtnClass}
          >
            <RefreshCw className="h-4 w-4" />
            Refresh Market Data
          </button>
        }
      />

      {/* Sub-navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3">
        {[
          { id: 'curves', label: `Yield Curves (${curves.length})` },
          {
            id: 'observations',
            label: `Observations & Spreads (${observationsQuery.data?.length ?? 0} / ${spreadsQuery.data?.length ?? 0})`,
          },
          { id: 'valuation', label: 'Market Valuation, Replay & Compare' },
        ].map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id as typeof tab)}
            className={`rounded-md px-3.5 py-2 text-xs font-medium transition-colors ${
              tab === item.id
                ? 'border border-teal-500/40 bg-teal-500/10 text-teal-300'
                : 'border border-slate-800 bg-[#0f172a] text-slate-400 hover:text-slate-200'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* TAB 1: YIELD CURVES */}
      {tab === 'curves' ? (
        <div className="space-y-6">
          {curvesQuery.isLoading ? (
            <SkeletonBlock className="h-72" />
          ) : curvesQuery.isError ? (
            <ErrorState
              message={curvesQuery.error.message}
              onRetry={() => curvesQuery.refetch()}
            />
          ) : curves.length === 0 ? (
            <Panel title="Yield Curve Explorer">
              <EmptyState
                title="No yield curves stored"
                description="Ingest market observations and construct a yield curve via POST /api/v1/curves to visualize reference curves."
              />
            </Panel>
          ) : (
            <div className="grid gap-6 lg:grid-cols-12">
              <Panel title="Stored Curves & Interpolation" className="lg:col-span-4">
                <div className="space-y-4">
                  <div>
                    <label htmlFor="curve-select" className={labelClass}>
                      Select Reference Yield Curve
                    </label>
                    <select
                      id="curve-select"
                      className={inputClass}
                      value={activeCurve?.curve_id ?? ''}
                      onChange={(e) => setSelectedCurveId(e.target.value)}
                    >
                      {curves.map((c) => (
                        <option key={c.curve_id} value={c.curve_id}>
                          {c.curve_name} v{c.curve_version} ({c.currency} · {c.yield_semantics})
                        </option>
                      ))}
                    </select>
                  </div>

                  {activeCurve ? (
                    <div className="space-y-2 rounded-md border border-slate-800 bg-[#090e1a] p-3 text-xs">
                      <div className="flex flex-wrap gap-1.5">
                        <Badge variant="teal">{activeCurve.yield_semantics}</Badge>
                        <Badge>{activeCurve.compounding_convention}</Badge>
                        {sourcesById.get(activeCurve.source_id)?.includes('SYNTHETIC') ? (
                          <Badge variant="amber">SYNTHETIC</Badge>
                        ) : null}
                      </div>
                      <div className="text-slate-400">
                        Valuation Date:{' '}
                        <span className="font-mono text-slate-200">
                          {activeCurve.valuation_date}
                        </span>
                      </div>
                      <div className="text-slate-400">
                        Day Count:{' '}
                        <span className="font-mono text-slate-200">
                          {activeCurve.day_count_convention}
                        </span>
                      </div>
                      <div className="text-slate-400">
                        Source:{' '}
                        <span className="text-slate-200">
                          {sourcesById.get(activeCurve.source_id) ?? shortUuid(activeCurve.source_id)}
                        </span>
                      </div>
                    </div>
                  ) : null}

                  <div className="border-t border-slate-800 pt-3">
                    <div className="mb-2 text-xs font-semibold text-slate-200">
                      Tenor Interpolation Tool
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label htmlFor="interp-tenor" className={labelClass}>
                          Tenor (Years)
                        </label>
                        <input
                          id="interp-tenor"
                          value={interpTenor}
                          onChange={(e) => setInterpTenor(e.target.value)}
                          className={`${inputClass} font-mono text-xs`}
                        />
                      </div>
                      <div>
                        <label htmlFor="interp-method" className={labelClass}>
                          Method
                        </label>
                        <select
                          id="interp-method"
                          value={interpMethod}
                          onChange={(e) => setInterpMethod(e.target.value as InterpolationMethod)}
                          className={`${inputClass} text-xs`}
                        >
                          <option value="LINEAR">LINEAR</option>
                          <option value="LINEAR_CONTINUOUS_ZERO">LINEAR_CONTINUOUS_ZERO</option>
                        </select>
                      </div>
                    </div>
                    <label className="mt-2 inline-flex items-center gap-2 text-xs text-slate-400">
                      <input
                        type="checkbox"
                        checked={allowExtrapolation}
                        onChange={(e) => setAllowExtrapolation(e.target.checked)}
                      />
                      Allow flat boundary extrapolation
                    </label>
                    <div className="mt-3 rounded-md border border-slate-800 bg-[#090e1a] p-3 text-xs">
                      {interpQuery.isLoading ? (
                        <span className="text-slate-400">Interpolating…</span>
                      ) : interpQuery.isError ? (
                        <span className="text-rose-400">{interpQuery.error.message}</span>
                      ) : interpQuery.data ? (
                        <div className="flex items-center justify-between">
                          <span className="text-slate-400">Interpolated Yield:</span>
                          <span className="font-mono text-sm font-semibold text-teal-300">
                            {formatPercentFromDecimal(interpQuery.data.yield_decimal, 4)}
                          </span>
                        </div>
                      ) : null}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => createSnapshotMutation.mutate()}
                    disabled={!activeCurve || createSnapshotMutation.isPending}
                    className={`${primaryBtnClass} w-full`}
                  >
                    <Camera className="h-4 w-4" />
                    {createSnapshotMutation.isPending
                      ? 'Creating Snapshot…'
                      : 'Pin Curve to Immutable Snapshot'}
                  </button>
                </div>
              </Panel>

              <Panel
                title={
                  activeCurve
                    ? `${activeCurve.curve_name} (v${activeCurve.curve_version})`
                    : 'Yield Curve'
                }
                subtitle="Maturity tenor (years) vs. reference yield (%)"
                className="lg:col-span-8"
              >
                {activeCurve ? (
                  <div className="space-y-5">
                    <YieldCurveChart curve={activeCurve} height={290} />
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-800 text-slate-400">
                            <th className="py-2 pr-4 font-medium">Tenor (Y)</th>
                            <th className="py-2 pr-4 font-medium">Maturity Date</th>
                            <th className="py-2 pr-4 text-right font-medium">Yield (%)</th>
                            <th className="py-2 font-medium">Observation ID</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                          {activeCurve.nodes.map((node) => (
                            <tr key={node.observation_id} className="hover:bg-slate-800/30">
                              <td className="py-1.5 pr-4 text-slate-200">{node.tenor_years}</td>
                              <td className="py-1.5 pr-4 text-slate-400">
                                {node.maturity_date ?? '—'}
                              </td>
                              <td className="py-1.5 pr-4 text-right text-teal-300">
                                {formatPercentFromDecimal(node.yield_decimal, 4)}
                              </td>
                              <td className="py-1.5 text-slate-400">{shortUuid(node.observation_id)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : null}
              </Panel>
            </div>
          )}
        </div>
      ) : null}

      {/* TAB 2: OBSERVATIONS & SPREADS */}
      {tab === 'observations' ? (
        <div className="space-y-6">
          <Panel
            title="Normalized Market Observations"
            subtitle="Ingested reference rates with data quality classifications"
            actions={
              <div className="flex flex-wrap gap-2">
                <select
                  aria-label="Filter by currency"
                  value={obsCurrencyFilter}
                  onChange={(e) => setObsCurrencyFilter(e.target.value)}
                  className={`${inputClass} w-28 py-1 text-xs`}
                >
                  <option value="">All CCY</option>
                  <option value="USD">USD</option>
                  <option value="EUR">EUR</option>
                  <option value="GBP">GBP</option>
                </select>
                <select
                  aria-label="Filter by quality"
                  value={obsQualityFilter}
                  onChange={(e) => setObsQualityFilter(e.target.value)}
                  className={`${inputClass} w-32 py-1 text-xs`}
                >
                  <option value="">All Quality</option>
                  <option value="VALID">VALID</option>
                  <option value="SUSPECT">SUSPECT</option>
                  <option value="STALE">STALE</option>
                  <option value="INVALID">INVALID</option>
                </select>
              </div>
            }
          >
            {observationsQuery.isLoading ? (
              <SkeletonBlock className="h-48" />
            ) : (observationsQuery.data?.length ?? 0) === 0 ? (
              <EmptyState
                title="No observations found"
                description="No market observations match the selected filter criteria."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2 pr-4 font-medium">Instrument</th>
                      <th className="py-2 pr-4 font-medium">Obs Date</th>
                      <th className="py-2 pr-4 text-right font-medium">Tenor (Y)</th>
                      <th className="py-2 pr-4 text-right font-medium">Normalized Yield</th>
                      <th className="py-2 pr-4 font-medium">Quality</th>
                      <th className="py-2 font-medium">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                    {observationsQuery.data?.slice(0, 50).map((obs) => (
                      <tr key={obs.observation_id} className="hover:bg-slate-800/30">
                        <td className="py-1.5 pr-4 text-slate-200">{obs.instrument_id}</td>
                        <td className="py-1.5 pr-4 text-slate-400">{obs.observation_date}</td>
                        <td className="py-1.5 pr-4 text-right text-slate-300">{obs.tenor_years}</td>
                        <td className="py-1.5 pr-4 text-right text-teal-300">
                          {formatPercentFromDecimal(obs.normalized_decimal_value, 4)}
                        </td>
                        <td className="py-1.5 pr-4 font-sans">
                          <Badge
                            variant={
                              obs.quality_status === 'VALID'
                                ? 'emerald'
                                : obs.quality_status === 'STALE'
                                  ? 'amber'
                                  : 'rose'
                            }
                          >
                            {obs.quality_status}
                          </Badge>
                        </td>
                        <td className="py-1.5 font-sans text-slate-400">
                          {sourcesById.get(obs.source_id) ?? shortUuid(obs.source_id)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          <Panel
            title="Credit Spread Observations"
            subtitle="Z-spread, I-spread, and G-spread are strictly typed and never interchanged"
          >
            {(spreadsQuery.data?.length ?? 0) === 0 ? (
              <EmptyState
                title="No credit spreads stored"
                description="Ingest credit spreads via POST /api/v1/credit-spreads to inspect or apply spread adjustments."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2 pr-4 font-medium">Spread ID</th>
                      <th className="py-2 pr-4 font-medium">Issuer / Bond</th>
                      <th className="py-2 pr-4 font-medium">Type</th>
                      <th className="py-2 pr-4 font-medium">Obs Date</th>
                      <th className="py-2 pr-4 text-right font-medium">Spread (bps)</th>
                      <th className="py-2 font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                    {spreadsQuery.data?.map((sp) => (
                      <tr key={sp.spread_id} className="hover:bg-slate-800/30">
                        <td className="py-1.5 pr-4 text-slate-400">{shortUuid(sp.spread_id)}</td>
                        <td className="py-1.5 pr-4 text-slate-200">{sp.issuer_or_bond_id}</td>
                        <td className="py-1.5 pr-4 font-sans">
                          <Badge variant="teal">{sp.spread_type}</Badge>
                        </td>
                        <td className="py-1.5 pr-4 text-slate-400">{sp.observation_date}</td>
                        <td className="py-1.5 pr-4 text-right text-slate-100">
                          {formatBps(sp.spread_bps)}
                        </td>
                        <td className="py-1.5 font-sans">
                          <button
                            type="button"
                            onClick={() => {
                              setSpreadId(sp.spread_id)
                              setTab('valuation')
                            }}
                            className="text-xs font-medium text-teal-400 hover:text-teal-300"
                          >
                            Use in Valuation →
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      ) : null}

      {/* TAB 3: MARKET VALUATION, REPLAY & COMPARE */}
      {tab === 'valuation' ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <Panel
            title="Market-Aware Valuation & Snapshot Replay"
            subtitle="Resolves reference yield + spread and delegates pricing to M3"
            className="lg:col-span-5"
          >
            <div className="space-y-4">
              <div>
                <label htmlFor="mv-bond-id" className={labelClass}>
                  Bond UUID
                </label>
                <input
                  id="mv-bond-id"
                  value={bondId}
                  onChange={(e) => setBondId(e.target.value)}
                  placeholder="Enter or select bond UUID…"
                  className={`${inputClass} font-mono text-xs`}
                />
                {knownBonds.length > 0 ? (
                  <select
                    aria-label="Quick select known bond"
                    className={`${inputClass} mt-1.5 text-xs`}
                    value={bondId}
                    onChange={(e) => setBondId(e.target.value)}
                  >
                    <option value="">— Select from session bonds —</option>
                    {knownBonds.map((b) => (
                      <option key={b.bond_id} value={b.bond_id}>
                        {b.name} ({shortUuid(b.bond_id)})
                      </option>
                    ))}
                  </select>
                ) : null}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="mv-val-date" className={labelClass}>
                    Valuation Date
                  </label>
                  <input
                    id="mv-val-date"
                    type="date"
                    value={valuationDate}
                    onChange={(e) => setValuationDate(e.target.value)}
                    className={inputClass}
                  />
                </div>
                <div>
                  <label htmlFor="mv-settle-date" className={labelClass}>
                    Settlement Date
                  </label>
                  <input
                    id="mv-settle-date"
                    type="date"
                    value={settlementDate}
                    onChange={(e) => setSettlementDate(e.target.value)}
                    className={inputClass}
                  />
                </div>
              </div>

              <div>
                <label htmlFor="mv-snapshot-id" className={labelClass}>
                  Snapshot UUID (required for Historical Replay)
                </label>
                <input
                  id="mv-snapshot-id"
                  value={snapshotId}
                  onChange={(e) => setSnapshotId(e.target.value)}
                  placeholder="Optional for live valuation; required for replay"
                  className={`${inputClass} font-mono text-xs`}
                />
                <div className="mt-1.5 flex gap-2">
                  <input
                    value={snapshotLookupId}
                    onChange={(e) => setSnapshotLookupId(e.target.value)}
                    placeholder="Load snapshot UUID…"
                    className={`${inputClass} font-mono text-xs`}
                  />
                  <button type="button" onClick={handleLoadSnapshot} className={secondaryBtnClass}>
                    <Search className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              <div>
                <label htmlFor="mv-spread-id" className={labelClass}>
                  Credit Spread UUID (optional)
                </label>
                <input
                  id="mv-spread-id"
                  value={spreadId}
                  onChange={(e) => setSpreadId(e.target.value)}
                  placeholder="Optional spread UUID"
                  className={`${inputClass} font-mono text-xs`}
                />
              </div>

              {loadedSnapshot ? (
                <div className="rounded-md border border-slate-800 bg-[#090e1a] p-3 text-xs text-slate-300">
                  <div className="font-semibold text-teal-300">Loaded Immutable Snapshot</div>
                  <div className="mt-1">
                    Date: <span className="font-mono">{loadedSnapshot.valuation_date}</span> · Curves:{' '}
                    {loadedSnapshot.curve_ids.length} · Observations:{' '}
                    {loadedSnapshot.observation_ids.length}
                  </div>
                </div>
              ) : null}

              {valError ? <ErrorState message={valError} /> : null}

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <button
                  type="button"
                  disabled={!bondId.trim() || resolveMutation.isPending}
                  onClick={async () => {
                    await ensureBondInSession(bondId.trim())
                    resolveMutation.mutate(basePayload())
                  }}
                  className={secondaryBtnClass}
                >
                  Resolve Yield
                </button>
                <button
                  type="button"
                  disabled={!bondId.trim() || valueMutation.isPending}
                  onClick={async () => {
                    await ensureBondInSession(bondId.trim())
                    valueMutation.mutate(basePayload())
                  }}
                  className={primaryBtnClass}
                >
                  <Play className="h-3.5 w-3.5" />
                  Value Bond
                </button>
                <button
                  type="button"
                  disabled={!bondId.trim() || !snapshotId.trim() || replayMutation.isPending}
                  onClick={async () => {
                    await ensureBondInSession(bondId.trim())
                    replayMutation.mutate({
                      ...basePayload(),
                      snapshot_id: snapshotId.trim(),
                    })
                  }}
                  className={secondaryBtnClass}
                >
                  <History className="h-3.5 w-3.5" />
                  Replay
                </button>
              </div>

              {/* Price Comparison */}
              <div className="border-t border-slate-800 pt-4">
                <div className="mb-2 text-xs font-semibold text-slate-200">
                  Compare vs. Observed Market Price
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <input
                    aria-label="Observed market price"
                    value={observedPrice}
                    onChange={(e) => setObservedPrice(e.target.value)}
                    className={`${inputClass} font-mono text-xs`}
                  />
                  <input
                    aria-label="Observed currency"
                    value={observedCurrency}
                    onChange={(e) => setObservedCurrency(e.target.value.toUpperCase())}
                    className={`${inputClass} font-mono text-xs`}
                  />
                  <select
                    aria-label="Observed price basis"
                    value={priceBasis}
                    onChange={(e) => setPriceBasis(e.target.value as ObservedPriceBasis)}
                    className={`${inputClass} text-xs`}
                  >
                    <option value="CLEAN">CLEAN</option>
                    <option value="DIRTY">DIRTY</option>
                  </select>
                </div>
                <button
                  type="button"
                  disabled={!bondId.trim() || compareMutation.isPending}
                  onClick={() =>
                    compareMutation.mutate({
                      ...basePayload(),
                      observed_price: observedPrice.trim(),
                      observed_currency: observedCurrency.trim(),
                      price_basis: priceBasis,
                    })
                  }
                  className={`${secondaryBtnClass} mt-2.5 w-full`}
                >
                  <GitCompare className="h-4 w-4" />
                  Compare Theoretical vs. Observed
                </button>
              </div>
            </div>
          </Panel>

          <div className="space-y-6 lg:col-span-7">
            {valuationRes ? (
              <Panel
                title="Market-Aware Valuation Result"
                subtitle={`Classification: ${valuationRes.valuation_classification}`}
                actions={<Badge variant="amber">{valuationRes.valuation_classification}</Badge>}
              >
                <div className="grid gap-4 sm:grid-cols-2">
                  <MetricCard
                    label="Clean Price"
                    value={formatCurrency(valuationRes.clean_price, valuationRes.currency)}
                    subvalue={`Settlement ${valuationRes.settlement_date}`}
                    tone="accent"
                  />
                  <MetricCard
                    label="Dirty Price"
                    value={formatCurrency(valuationRes.dirty_price, valuationRes.currency)}
                    subvalue={`Resolved Yield ${formatPercentFromDecimal(valuationRes.pricing_yield, 4)}`}
                  />
                  <MetricCard
                    label="Modified Duration / Convexity"
                    value={`${formatDecimal(valuationRes.modified_duration, 4)} / ${formatDecimal(valuationRes.convexity, 2)}`}
                    subvalue={`DV01 ${formatCurrency(valuationRes.dv01, valuationRes.currency)}`}
                  />
                  <MetricCard
                    label="Provenance Curve"
                    value={`${valuationRes.provenance.curve_name} v${valuationRes.provenance.curve_version}`}
                    subvalue={
                      valuationRes.snapshot_id
                        ? `Snapshot ${shortUuid(valuationRes.snapshot_id)}`
                        : 'Latest curve (unpinned)'
                    }
                  />
                </div>
                {valuationRes.warnings.length > 0 ? (
                  <div className="mt-4 rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
                    {valuationRes.warnings.map((w, i) => (
                      <div key={i}>• {w}</div>
                    ))}
                  </div>
                ) : null}
              </Panel>
            ) : resolvedYield ? (
              <Panel title="Resolved Reference Yield">
                <div className="grid gap-4 sm:grid-cols-3">
                  <MetricCard
                    label="Resolved Market Yield"
                    value={formatPercentFromDecimal(resolvedYield.resolved_market_yield, 4)}
                    tone="accent"
                  />
                  <MetricCard
                    label="Reference Yield"
                    value={formatPercentFromDecimal(resolvedYield.interpolated_reference_yield, 4)}
                    subvalue={`${resolvedYield.reference_yield_semantics} · ${resolvedYield.target_tenor_years}Y`}
                  />
                  <MetricCard
                    label="Spread"
                    value={resolvedYield.spread_bps ? formatBps(resolvedYield.spread_bps) : '0.0 bps'}
                    subvalue={resolvedYield.spread_type ?? 'No spread'}
                  />
                </div>
              </Panel>
            ) : (
              <Panel title="Market Valuation Output">
                <EmptyState
                  title="No market valuation executed yet"
                  description="Provide a persisted bond UUID and run Resolve Yield, Value Bond, or Replay Snapshot."
                />
              </Panel>
            )}

            {comparisonRes ? (
              <Panel title="Theoretical vs. Observed Price Comparison">
                <div className="grid gap-4 sm:grid-cols-3">
                  <MetricCard
                    label={`Theoretical (${comparisonRes.theoretical_price_basis})`}
                    value={formatCurrency(
                      comparisonRes.theoretical_price_basis === 'CLEAN'
                        ? comparisonRes.theoretical_clean_price
                        : comparisonRes.theoretical_dirty_price,
                      comparisonRes.currency,
                    )}
                  />
                  <MetricCard
                    label={`Observed (${comparisonRes.observed_price_basis})`}
                    value={formatCurrency(
                      comparisonRes.observed_market_price,
                      comparisonRes.currency,
                    )}
                  />
                  <MetricCard
                    label="Difference"
                    value={formatCurrency(comparisonRes.price_difference, comparisonRes.currency)}
                    subvalue={`${formatDecimal(comparisonRes.percentage_difference, 3)}%`}
                    tone={Number(comparisonRes.price_difference) >= 0 ? 'positive' : 'negative'}
                  />
                </div>
              </Panel>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  )
}
