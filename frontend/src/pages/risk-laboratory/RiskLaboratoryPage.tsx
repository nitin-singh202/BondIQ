import { useEffect, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Activity, ArrowLeft, Play } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { bondiqApi } from '../../api/endpoints'
import type {
  BondResponse,
  BondRiskResponse,
  ScenarioAnalysisResponse,
  SensitivityProfileResponse,
  YieldShiftScenarioInput,
} from '../../api/types'
import { useToast } from '../../components/feedback/toastContext'
import {
  Badge,
  EmptyState,
  ErrorState,
  MetricCard,
  PageHeader,
  Panel,
  inputClass,
  labelClass,
  primaryBtnClass,
  secondaryBtnClass,
} from '../../components/ui/Primitives'
import { BondSelectorBar } from '../../features/bonds/BondSelectorPanel'
import {
  getActivePricingContext,
  getKnownBonds,
  saveActivePricingContext,
  saveKnownBond,
} from '../../features/session/workspaceStore'
import {
  formatBps,
  formatCurrency,
  formatDecimal,
  formatPercentFromDecimal,
  formatSignedDecimal,
} from '../../utils/format'

export function RiskLaboratoryPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  const { pushToast } = useToast()

  const initialCtx = getActivePricingContext()
  const [knownBonds, setKnownBonds] = useState<BondResponse[]>(() => getKnownBonds())
  const [selectedBondId, setSelectedBondId] = useState<string>(
    searchParams.get('bondId') || initialCtx.bondId || knownBonds[0]?.bond_id || '',
  )
  const [settlementDate, setSettlementDate] = useState<string>(
    searchParams.get('settlement') || initialCtx.settlementDate || '2024-06-10',
  )
  const [baseYield, setBaseYield] = useState<string>(
    searchParams.get('yield') || initialCtx.annualYield || '0.055',
  )
  const [customShiftsText, setCustomShiftsText] = useState<string>(
    '-200, -100, -50, -25, 0, 25, 50, 100, 200',
  )
  const [minShiftBps, setMinShiftBps] = useState<string>('-200')
  const [maxShiftBps, setMaxShiftBps] = useState<string>('200')
  const [stepBps, setStepBps] = useState<string>('25')

  const [riskResult, setRiskResult] = useState<BondRiskResponse | null>(null)
  const [scenarioResult, setScenarioResult] = useState<ScenarioAnalysisResponse | null>(null)
  const [sensitivityResult, setSensitivityResult] = useState<SensitivityProfileResponse | null>(
    null,
  )
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const selectedBond = knownBonds.find((b) => b.bond_id === selectedBondId) ?? null

  useEffect(() => {
    saveActivePricingContext({
      bondId: selectedBondId,
      settlementDate,
      annualYield: baseYield,
    })
  }, [selectedBondId, settlementDate, baseYield])

  const runAllMutation = useMutation({
    mutationFn: async (params: {
      bondId: string
      settlementDate: string
      baseYield: string
      scenarios?: YieldShiftScenarioInput[]
      minShiftBps: string
      maxShiftBps: string
      stepBps: string
    }) => {
      const [risk, scenarios, sensitivity] = await Promise.all([
        bondiqApi.calculateRisk({
          bond_id: params.bondId,
          settlement_date: params.settlementDate,
          annual_yield: params.baseYield,
        }),
        bondiqApi.runScenarios({
          bond_id: params.bondId,
          settlement_date: params.settlementDate,
          base_yield: params.baseYield,
          scenarios: params.scenarios ?? null,
        }),
        bondiqApi.runSensitivity({
          bond_id: params.bondId,
          settlement_date: params.settlementDate,
          base_yield: params.baseYield,
          min_shift_bps: params.minShiftBps,
          max_shift_bps: params.maxShiftBps,
          step_bps: params.stepBps,
        }),
      ])
      return { risk, scenarios, sensitivity }
    },
    onSuccess: ({ risk, scenarios, sensitivity }) => {
      setRiskResult(risk)
      setScenarioResult(scenarios)
      setSensitivityResult(sensitivity)
      setErrorMsg(null)
      pushToast({
        type: 'success',
        title: 'Risk & scenario analysis complete',
        message: `${scenarios.scenarios.length} scenarios · ${sensitivity.points.length} sensitivity points`,
      })
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'Risk analysis failed'
      setErrorMsg(msg)
      pushToast({ type: 'error', title: 'Risk analysis failed', message: msg })
    },
  })

  const handleRunAnalysis = (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedBondId) {
      setErrorMsg('Select or create a bond first.')
      return
    }
    const rawShifts = customShiftsText
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
    if (rawShifts.length === 0) {
      setErrorMsg('Enter at least one scenario shift in basis points.')
      return
    }
    for (const s of rawShifts) {
      if (Number.isNaN(Number(s))) {
        setErrorMsg(`Invalid basis-point shift: "${s}"`)
        return
      }
    }
    const scenarios: YieldShiftScenarioInput[] = rawShifts.map((shift, idx) => ({
      scenario_id: `shift_${shift}_${idx}`,
      shift_bps: shift,
      label: `${Number(shift) > 0 ? '+' : ''}${shift} bps`,
    }))
    runAllMutation.mutate({
      bondId: selectedBondId,
      settlementDate,
      baseYield: baseYield.trim(),
      scenarios,
      minShiftBps: minShiftBps.trim(),
      maxShiftBps: maxShiftBps.trim(),
      stepBps: stepBps.trim(),
    })
  }

  const chartData =
    sensitivityResult?.points.map((pt) => ({
      yieldPct: Number(pt.yield_value) * 100,
      shiftBps: Number(pt.shift_bps),
      exactDirty: Number(pt.dirty_price),
      durApprox: Number(pt.duration_approx_dirty_price),
      durConvApprox: Number(pt.duration_convexity_approx_dirty_price),
    })) ?? []

  const baseYieldPct = sensitivityResult ? Number(sensitivityResult.base_yield) * 100 : null

  return (
    <div className="space-y-6">
      <PageHeader
        title="Risk & Scenario Laboratory"
        description="Macaulay/Modified duration, analytical convexity, central-difference DV01, exact parallel yield-shift repricing, and Taylor approximation comparison."
        badge={<Badge variant="teal">M3 + M6 Quantitative Analytics</Badge>}
        actions={
          selectedBond ? (
            <button
              type="button"
              onClick={() =>
                navigate(
                  `/pricing?bondId=${selectedBond.bond_id}&settlement=${settlementDate}&yield=${baseYield}`,
                )
              }
              className={secondaryBtnClass}
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Bond Pricing
            </button>
          ) : null
        }
      />

      <BondSelectorBar
        knownBonds={knownBonds}
        selectedBond={selectedBond}
        onSelectBond={(bond) => {
          setSelectedBondId(bond.bond_id)
          setSearchParams({ bondId: bond.bond_id })
        }}
        onBondCreatedOrLoaded={(bond) => {
          setKnownBonds(saveKnownBond(bond))
          setSelectedBondId(bond.bond_id)
          setSearchParams({ bondId: bond.bond_id })
        }}
      />

      {/* Parameters Form */}
      <Panel title="Scenario & Sensitivity Parameters" subtitle="All repriced outputs come directly from M3">
        <form onSubmit={handleRunAnalysis} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <div>
            <label htmlFor="risk-settle" className={labelClass}>
              Settlement Date
            </label>
            <input
              id="risk-settle"
              type="date"
              value={settlementDate}
              onChange={(e) => setSettlementDate(e.target.value)}
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="risk-yield" className={labelClass}>
              Base Yield (decimal)
            </label>
            <input
              id="risk-yield"
              value={baseYield}
              onChange={(e) => setBaseYield(e.target.value)}
              className={`${inputClass} font-mono`}
            />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="risk-shifts" className={labelClass}>
              Scenario Shifts (bps, comma-separated)
            </label>
            <input
              id="risk-shifts"
              value={customShiftsText}
              onChange={(e) => setCustomShiftsText(e.target.value)}
              className={`${inputClass} font-mono text-xs`}
            />
          </div>
          <div>
            <label htmlFor="sens-range" className={labelClass}>
              Grid Min / Max / Step (bps)
            </label>
            <div className="grid grid-cols-3 gap-1.5">
              <input
                id="sens-range"
                aria-label="Min shift bps"
                value={minShiftBps}
                onChange={(e) => setMinShiftBps(e.target.value)}
                className={`${inputClass} px-2 font-mono text-xs`}
              />
              <input
                aria-label="Max shift bps"
                value={maxShiftBps}
                onChange={(e) => setMaxShiftBps(e.target.value)}
                className={`${inputClass} px-2 font-mono text-xs`}
              />
              <input
                aria-label="Step bps"
                value={stepBps}
                onChange={(e) => setStepBps(e.target.value)}
                className={`${inputClass} px-2 font-mono text-xs`}
              />
            </div>
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={runAllMutation.isPending || !selectedBondId}
              className={`${primaryBtnClass} w-full`}
            >
              <Play className="h-4 w-4" />
              {runAllMutation.isPending ? 'Running…' : 'Run Analysis'}
            </button>
          </div>
        </form>
        {errorMsg ? <div className="mt-4"><ErrorState message={errorMsg} /></div> : null}
      </Panel>

      {/* Risk Metrics */}
      {riskResult ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard
            label="Macaulay Duration"
            value={`${formatDecimal(riskResult.macaulay_duration, 4)} yrs`}
            subvalue={`Base Yield ${formatPercentFromDecimal(riskResult.annual_yield, 3)}`}
            tooltip="Weighted average time to receipt of cashflows using present-value weights."
          />
          <MetricCard
            label="Modified Duration"
            value={`${formatDecimal(riskResult.modified_duration, 4)}`}
            subvalue="First-order yield sensitivity"
            tone="accent"
            tooltip="Macaulay duration divided by (1 + y/m); approximates percentage price change per 100 bps."
          />
          <MetricCard
            label="Convexity"
            value={formatDecimal(riskResult.convexity, 4)}
            subvalue="Second-order curvature"
            tooltip="Measures curvature of the price-yield relationship; positive for option-free bullet bonds."
          />
          <MetricCard
            label="DV01"
            value={formatCurrency(riskResult.dv01, riskResult.currency)}
            subvalue={`Signed 1bp: ${formatSignedDecimal(riskResult.signed_price_change_1bp, 4)}`}
            tooltip="Dollar value of a 1 basis point (0.01%) yield shift via central finite difference."
          />
        </div>
      ) : (
        <Panel title="Risk Metrics & Sensitivity">
          <EmptyState
            title="Run risk & scenario analysis"
            description="Select a bond instrument and click Run Analysis to compute M3 risk metrics, exact yield-shift scenarios, and sensitivity curves."
          />
        </Panel>
      )}

      {/* Sensitivity Chart */}
      {sensitivityResult ? (
        <Panel
          title="Price-Yield Sensitivity Profile"
          subtitle="Exact M3 Dirty Price vs. Duration-Only and Duration + Convexity Approximations"
          actions={
            <div className="flex items-center gap-2">
              <Badge variant="teal">EXACT (M3)</Badge>
              <Badge variant="amber">APPROX (Taylor)</Badge>
            </div>
          }
        >
          <div style={{ width: '100%', height: 340 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 12, right: 20, left: 4, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="yieldPct"
                  type="number"
                  domain={['dataMin', 'dataMax']}
                  tickFormatter={(v) => `${Number(v).toFixed(2)}%`}
                  stroke="#64748b"
                  tick={{ fontSize: 11, fill: '#94a3b8' }}
                />
                <YAxis
                  domain={['auto', 'auto']}
                  tickFormatter={(v) => formatDecimal(v, 0)}
                  stroke="#64748b"
                  tick={{ fontSize: 11, fill: '#94a3b8' }}
                  width={68}
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const pt = payload[0].payload as (typeof chartData)[number]
                    return (
                      <div className="rounded-md border border-slate-700 bg-[#0b1120] p-3 text-xs shadow-xl">
                        <div className="font-semibold text-slate-100">
                          Yield: {pt.yieldPct.toFixed(3)}% ({formatBps(pt.shiftBps)})
                        </div>
                        <div className="mt-1.5 space-y-1 font-mono tabular-nums">
                          <div className="text-teal-300">
                            Exact Dirty (M3): {formatCurrency(pt.exactDirty, sensitivityResult.currency)}
                          </div>
                          <div className="text-amber-300">
                            Dur + Conv Approx:{' '}
                            {formatCurrency(pt.durConvApprox, sensitivityResult.currency)}
                          </div>
                          <div className="text-slate-400">
                            Duration-Only Approx:{' '}
                            {formatCurrency(pt.durApprox, sensitivityResult.currency)}
                          </div>
                        </div>
                      </div>
                    )
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                {baseYieldPct !== null ? (
                  <ReferenceLine
                    x={baseYieldPct}
                    stroke="#64748b"
                    strokeDasharray="4 4"
                    label={{ value: 'Base Yield', fill: '#94a3b8', fontSize: 11 }}
                  />
                ) : null}
                <Line
                  type="monotone"
                  dataKey="exactDirty"
                  name="Exact Dirty Price (M3)"
                  stroke="#14b8a6"
                  strokeWidth={2.5}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="durConvApprox"
                  name="Dur + Convexity Approx"
                  stroke="#f59e0b"
                  strokeWidth={1.75}
                  strokeDasharray="5 3"
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="durApprox"
                  name="Duration-Only Approx"
                  stroke="#64748b"
                  strokeWidth={1.5}
                  strokeDasharray="2 3"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      ) : null}

      {/* Scenario Table */}
      {scenarioResult ? (
        <Panel
          title="Yield Scenario Repricing Table"
          subtitle="Comparison of exact M3 repriced dirty/clean changes against analytical duration and convexity approximations"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2.5 pr-4 font-medium">Shift</th>
                  <th className="py-2.5 pr-4 text-right font-medium">Scenario Yield</th>
                  <th className="py-2.5 pr-4 text-right font-medium">Exact Clean (M3)</th>
                  <th className="py-2.5 pr-4 text-right font-medium">Exact Dirty (M3)</th>
                  <th className="py-2.5 pr-4 text-right font-medium">Exact Δ Dirty</th>
                  <th className="py-2.5 pr-4 text-right font-medium">Dur-Only Δ (Approx)</th>
                  <th className="py-2.5 pr-4 text-right font-medium">Dur+Conv Δ (Approx)</th>
                  <th className="py-2.5 text-right font-medium">Dur+Conv Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                {scenarioResult.scenarios.map((sc) => {
                  const delta = Number(sc.dirty_price_change)
                  const isZero = Number(sc.shift_bps) === 0
                  return (
                    <tr
                      key={sc.scenario_id}
                      className={isZero ? 'bg-teal-500/5' : 'hover:bg-slate-800/30'}
                    >
                      <td className="py-2 pr-4 font-semibold text-slate-200">
                        <div className="flex items-center gap-1.5">
                          <Activity className="h-3 w-3 text-slate-500" />
                          {formatBps(sc.shift_bps)}
                          {isZero ? <Badge variant="teal">BASE</Badge> : null}
                        </div>
                      </td>
                      <td className="py-2 pr-4 text-right text-slate-300">
                        {formatPercentFromDecimal(sc.scenario_yield, 3)}
                      </td>
                      <td className="py-2 pr-4 text-right text-slate-200">
                        {formatCurrency(sc.clean_price, scenarioResult.currency)}
                      </td>
                      <td className="py-2 pr-4 text-right text-slate-100">
                        {formatCurrency(sc.dirty_price, scenarioResult.currency)}
                      </td>
                      <td
                        className={`py-2 pr-4 text-right font-semibold ${
                          delta > 0
                            ? 'text-emerald-400'
                            : delta < 0
                              ? 'text-rose-400'
                              : 'text-slate-400'
                        }`}
                      >
                        {formatSignedDecimal(sc.dirty_price_change, 2)} (
                        {formatSignedDecimal(sc.dirty_price_pct_change, 2)}%)
                      </td>
                      <td className="py-2 pr-4 text-right text-slate-400">
                        {formatSignedDecimal(sc.duration_approx_dirty_change, 2)}
                      </td>
                      <td className="py-2 pr-4 text-right text-amber-300">
                        {formatSignedDecimal(sc.duration_convexity_approx_dirty_change, 2)}
                      </td>
                      <td className="py-2 text-right text-slate-400">
                        {formatSignedDecimal(sc.approximation_error_duration_convexity, 4)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Panel>
      ) : null}
    </div>
  )
}
