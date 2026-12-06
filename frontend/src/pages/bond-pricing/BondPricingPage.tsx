import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Activity, ArrowRight, Calculator, Globe } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { bondiqApi } from '../../api/endpoints'
import type {
  BondPriceResponse,
  BondResponse,
  BondYTMResponse,
} from '../../api/types'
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
import { BondSelectorBar } from '../../features/bonds/BondSelectorPanel'
import {
  getActivePricingContext,
  getKnownBonds,
  saveActivePricingContext,
  saveKnownBond,
} from '../../features/session/workspaceStore'
import {
  formatCurrency,
  formatDecimal,
  formatPercentFromDecimal,
} from '../../utils/format'

export function BondPricingPage() {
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
  const [annualYield, setAnnualYield] = useState<string>(
    searchParams.get('yield') || initialCtx.annualYield || '0.055',
  )
  const [mode, setMode] = useState<'price' | 'ytm'>('price')
  const [ytmPriceBasis, setYtmPriceBasis] = useState<'clean' | 'dirty'>('clean')
  const [ytmTargetPrice, setYtmTargetPrice] = useState<string>('995.00')
  const [scheduleTab, setScheduleTab] = useState<'cashflows' | 'schedule'>('cashflows')

  const [priceResult, setPriceResult] = useState<BondPriceResponse | null>(null)
  const [ytmResult, setYtmResult] = useState<BondYTMResponse | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const selectedBond = knownBonds.find((b) => b.bond_id === selectedBondId) ?? null

  // If bondId in URL is not in knownBonds, fetch it from backend
  useEffect(() => {
    const urlId = searchParams.get('bondId')
    if (urlId && !knownBonds.some((b) => b.bond_id === urlId)) {
      bondiqApi
        .getBond(urlId)
        .then((bond) => {
          setKnownBonds(saveKnownBond(bond))
          setSelectedBondId(bond.bond_id)
        })
        .catch(() => {})
    }
  }, [searchParams, knownBonds])

  useEffect(() => {
    saveActivePricingContext({
      bondId: selectedBondId,
      settlementDate,
      annualYield,
    })
  }, [selectedBondId, settlementDate, annualYield])

  const cashFlowsQuery = useQuery({
    queryKey: ['bond', selectedBondId, 'cashflows'],
    queryFn: ({ signal }) => bondiqApi.getBondCashFlows(selectedBondId, signal),
    enabled: Boolean(selectedBondId),
  })

  const scheduleQuery = useQuery({
    queryKey: ['bond', selectedBondId, 'schedule'],
    queryFn: ({ signal }) => bondiqApi.getBondSchedule(selectedBondId, signal),
    enabled: Boolean(selectedBondId),
  })

  const priceMutation = useMutation({
    mutationFn: bondiqApi.priceBond,
    onSuccess: (res) => {
      setPriceResult(res)
      setYtmResult(null)
      setFormError(null)
      pushToast({
        type: 'success',
        title: 'Bond priced',
        message: `Clean ${formatCurrency(res.clean_price, res.currency)} · Dirty ${formatCurrency(res.dirty_price, res.currency)}`,
      })
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'Pricing failed'
      setFormError(msg)
      pushToast({ type: 'error', title: 'Pricing failed', message: msg })
    },
  })

  const ytmMutation = useMutation({
    mutationFn: bondiqApi.solveYtm,
    onSuccess: (res) => {
      setYtmResult(res)
      setPriceResult(null)
      setAnnualYield(res.annual_ytm)
      setFormError(null)
      pushToast({
        type: 'success',
        title: 'YTM solved',
        message: `Annual YTM ${formatPercentFromDecimal(res.annual_ytm, 4)} (${res.iterations} iters)`,
      })
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'YTM solve failed'
      setFormError(msg)
      pushToast({ type: 'error', title: 'YTM solve failed', message: msg })
    },
  })

  const handleSelectBond = (bond: BondResponse) => {
    setSelectedBondId(bond.bond_id)
    setPriceResult(null)
    setYtmResult(null)
    setFormError(null)
    setSearchParams({ bondId: bond.bond_id })
  }

  const handleBondLoaded = (bond: BondResponse) => {
    setKnownBonds(saveKnownBond(bond))
    handleSelectBond(bond)
  }

  const handleCalculate = (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedBondId) {
      setFormError('Select or create a bond instrument first.')
      return
    }
    if (!settlementDate) {
      setFormError('Settlement date is required.')
      return
    }
    if (mode === 'price') {
      if (!annualYield.trim() || Number.isNaN(Number(annualYield))) {
        setFormError('Enter a valid finite decimal annual yield (e.g. 0.055 for 5.5%).')
        return
      }
      priceMutation.mutate({
        bond_id: selectedBondId,
        settlement_date: settlementDate,
        annual_yield: annualYield.trim(),
      })
    } else {
      if (!ytmTargetPrice.trim() || Number(ytmTargetPrice) <= 0) {
        setFormError('Enter a positive target price for YTM root-finding.')
        return
      }
      ytmMutation.mutate({
        bond_id: selectedBondId,
        settlement_date: settlementDate,
        clean_price: ytmPriceBasis === 'clean' ? ytmTargetPrice.trim() : null,
        dirty_price: ytmPriceBasis === 'dirty' ? ytmTargetPrice.trim() : null,
      })
    }
  }

  const isPending = priceMutation.isPending || ytmMutation.isPending
  const activeCurrency = priceResult?.currency ?? ytmResult?.currency ?? selectedBond?.currency ?? 'USD'
  const effectiveYield = ytmResult?.annual_ytm ?? priceResult?.annual_yield ?? annualYield

  return (
    <div className="space-y-6">
      <PageHeader
        title="Bond Pricing Terminal"
        description="Deterministic clean/dirty pricing, accrued interest, Brent YTM root-finding, and contractual coupon cashflows powered by the M2/M3 Python engine."
        badge={<Badge variant="teal">M3 Deterministic Engine</Badge>}
        actions={
          selectedBond ? (
            <>
              <button
                type="button"
                onClick={() =>
                  navigate(
                    `/risk?bondId=${selectedBond.bond_id}&settlement=${settlementDate}&yield=${effectiveYield}`,
                  )
                }
                className={secondaryBtnClass}
              >
                <Activity className="h-4 w-4 text-teal-400" />
                Analyze Risk
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() =>
                  navigate(
                    `/market?bondId=${selectedBond.bond_id}&settlement=${settlementDate}`,
                  )
                }
                className={secondaryBtnClass}
              >
                <Globe className="h-4 w-4 text-teal-400" />
                Market Valuation
              </button>
            </>
          ) : null
        }
      />

      <BondSelectorBar
        knownBonds={knownBonds}
        selectedBond={selectedBond}
        onSelectBond={handleSelectBond}
        onBondCreatedOrLoaded={handleBondLoaded}
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Pricing Controls */}
        <Panel
          title="Valuation Inputs"
          subtitle="Configure settlement date and yield or target price"
          className="min-w-0 lg:col-span-4"
        >
          <form onSubmit={handleCalculate} className="space-y-4">
            <div className="grid grid-cols-2 gap-2 rounded-md bg-[#090e1a] p-1 border border-slate-800">
              <button
                type="button"
                onClick={() => setMode('price')}
                className={`rounded py-1.5 text-xs font-medium transition-colors ${
                  mode === 'price'
                    ? 'bg-teal-700 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Price from Yield
              </button>
              <button
                type="button"
                onClick={() => setMode('ytm')}
                className={`rounded py-1.5 text-xs font-medium transition-colors ${
                  mode === 'ytm'
                    ? 'bg-teal-700 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Solve YTM
              </button>
            </div>

            <div>
              <label htmlFor="pricing-settlement" className={labelClass}>
                Settlement Date
              </label>
              <input
                id="pricing-settlement"
                type="date"
                value={settlementDate}
                onChange={(e) => setSettlementDate(e.target.value)}
                className={inputClass}
              />
            </div>

            {mode === 'price' ? (
              <div>
                <label htmlFor="pricing-yield" className={labelClass}>
                  Annual Yield (decimal, e.g. 0.055 = 5.50%)
                </label>
                <input
                  id="pricing-yield"
                  type="text"
                  value={annualYield}
                  onChange={(e) => setAnnualYield(e.target.value)}
                  className={`${inputClass} font-mono`}
                />
                <p className="mt-1 text-[11px] text-slate-400">
                  Nominal annual yield compounded at coupon frequency.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                <div>
                  <label htmlFor="ytm-basis" className={labelClass}>
                    Input Price Basis
                  </label>
                  <select
                    id="ytm-basis"
                    value={ytmPriceBasis}
                    onChange={(e) => setYtmPriceBasis(e.target.value as 'clean' | 'dirty')}
                    className={inputClass}
                  >
                    <option value="clean">Clean Price</option>
                    <option value="dirty">Dirty Price</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="ytm-target-price" className={labelClass}>
                    Target {ytmPriceBasis === 'clean' ? 'Clean' : 'Dirty'} Price ({activeCurrency})
                  </label>
                  <input
                    id="ytm-target-price"
                    type="text"
                    value={ytmTargetPrice}
                    onChange={(e) => setYtmTargetPrice(e.target.value)}
                    className={`${inputClass} font-mono`}
                  />
                </div>
              </div>
            )}

            {formError ? <ErrorState message={formError} /> : null}

            <button
              type="submit"
              disabled={isPending || !selectedBondId}
              className={`${primaryBtnClass} w-full`}
            >
              <Calculator className="h-4 w-4" />
              {isPending
                ? 'Calculating…'
                : mode === 'price'
                  ? 'Calculate Bond Price'
                  : 'Solve Yield to Maturity'}
            </button>
          </form>
        </Panel>

        {/* Right: Valuation Outputs */}
        <div className="min-w-0 space-y-6 lg:col-span-8">
          {priceResult ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                label="Clean Price"
                value={formatCurrency(priceResult.clean_price, priceResult.currency)}
                subvalue="Dirty minus accrued interest"
                tone="accent"
                tooltip="Market-quoted price excluding accrued coupon interest since the last coupon date."
              />
              <MetricCard
                label="Dirty Price"
                value={formatCurrency(priceResult.dirty_price, priceResult.currency)}
                subvalue={`${priceResult.future_cash_flow_count} future cashflows`}
                tooltip="Full present value of all future contractual cashflows discounted from settlement."
              />
              <MetricCard
                label="Accrued Interest"
                value={formatCurrency(priceResult.accrued_interest, priceResult.currency)}
                subvalue={selectedBond?.day_count_convention}
                tooltip="Interest earned from the prior coupon date to the settlement date."
              />
              <MetricCard
                label="Compounding / Yield"
                value={formatPercentFromDecimal(priceResult.annual_yield, 3)}
                subvalue={`${priceResult.compounding_frequency} compounding`}
              />
            </div>
          ) : ytmResult ? (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <MetricCard
                  label="Annual YTM"
                  value={formatPercentFromDecimal(ytmResult.annual_ytm, 4)}
                  subvalue={`Solver: ${ytmResult.solver_name}`}
                  tone="accent"
                  badge={
                    <Badge variant={ytmResult.converged ? 'emerald' : 'rose'}>
                      {ytmResult.converged ? 'Converged' : 'Not Converged'}
                    </Badge>
                  }
                />
                <MetricCard
                  label="Clean Price"
                  value={formatCurrency(ytmResult.clean_price, ytmResult.currency)}
                  subvalue={`Settlement ${ytmResult.settlement_date}`}
                />
                <MetricCard
                  label="Dirty Price"
                  value={formatCurrency(ytmResult.dirty_price, ytmResult.currency)}
                  subvalue={`Accrued ${formatCurrency(ytmResult.accrued_interest, ytmResult.currency)}`}
                />
                <MetricCard
                  label="Solver Diagnostics"
                  value={`${ytmResult.iterations} iters`}
                  subvalue={`Residual: ${ytmResult.pricing_residual}`}
                />
              </div>
            </div>
          ) : (
            <Panel title="Valuation Output">
              <EmptyState
                title="Ready to price"
                description="Select or create a bond instrument, confirm settlement date and yield/price inputs, and click Calculate Bond Price."
              />
            </Panel>
          )}

          {/* Cashflow & Coupon Schedule Tabs */}
          <Panel
            title="Contractual Schedule & Cashflows"
            subtitle={
              selectedBond
                ? `Unadjusted contractual dates · ${selectedBond.day_count_convention}`
                : 'Select a bond to inspect cashflows'
            }
            actions={
              <div className="flex rounded-md border border-slate-800 bg-[#090e1a] p-0.5">
                <button
                  type="button"
                  onClick={() => setScheduleTab('cashflows')}
                  className={`rounded px-2.5 py-1 text-xs font-medium ${
                    scheduleTab === 'cashflows'
                      ? 'bg-slate-800 text-teal-300'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  Cashflows ({cashFlowsQuery.data?.cash_flows.length ?? 0})
                </button>
                <button
                  type="button"
                  onClick={() => setScheduleTab('schedule')}
                  className={`rounded px-2.5 py-1 text-xs font-medium ${
                    scheduleTab === 'schedule'
                      ? 'bg-slate-800 text-teal-300'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  Schedule ({scheduleQuery.data?.periods.length ?? 0})
                </button>
              </div>
            }
          >
            {!selectedBondId ? (
              <EmptyState
                title="No bond selected"
                description="Create a bond or load an existing bond UUID above to inspect its deterministic coupon schedule and cashflows."
              />
            ) : scheduleTab === 'cashflows' ? (
              cashFlowsQuery.isLoading ? (
                <SkeletonBlock className="h-48" />
              ) : cashFlowsQuery.isError ? (
                <ErrorState
                  message={cashFlowsQuery.error.message}
                  onRetry={() => cashFlowsQuery.refetch()}
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="py-2.5 pr-4 font-medium">#</th>
                        <th className="py-2.5 pr-4 font-medium">Payment Date</th>
                        <th className="py-2.5 pr-4 font-medium">Type</th>
                        <th className="py-2.5 pr-4 text-right font-medium">Year Frac</th>
                        <th className="py-2.5 pr-4 text-right font-medium">Coupon</th>
                        <th className="py-2.5 pr-4 text-right font-medium">Principal</th>
                        <th className="py-2.5 text-right font-medium">Total Cashflow</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                      {cashFlowsQuery.data?.cash_flows.map((cf) => (
                        <tr key={cf.period_number} className="hover:bg-slate-800/30">
                          <td className="py-2 pr-4 text-slate-400">{cf.period_number}</td>
                          <td className="py-2 pr-4 text-slate-200">{cf.payment_date}</td>
                          <td className="py-2 pr-4 font-sans">
                            <Badge
                              variant={
                                cf.cash_flow_type === 'COUPON_AND_PRINCIPAL' ? 'teal' : 'neutral'
                              }
                            >
                              {cf.cash_flow_type}
                            </Badge>
                          </td>
                          <td className="py-2 pr-4 text-right text-slate-300">
                            {formatDecimal(cf.year_fraction, 6)}
                          </td>
                          <td className="py-2 pr-4 text-right text-slate-200">
                            {formatCurrency(cf.coupon_amount, cf.currency)}
                          </td>
                          <td className="py-2 pr-4 text-right text-slate-300">
                            {formatCurrency(cf.principal_amount, cf.currency)}
                          </td>
                          <td className="py-2 text-right font-semibold text-teal-300">
                            {formatCurrency(cf.total_amount, cf.currency)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )
            ) : scheduleQuery.isLoading ? (
              <SkeletonBlock className="h-48" />
            ) : scheduleQuery.isError ? (
              <ErrorState
                message={scheduleQuery.error.message}
                onRetry={() => scheduleQuery.refetch()}
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2.5 pr-4 font-medium">#</th>
                      <th className="py-2.5 pr-4 font-medium">Accrual Start</th>
                      <th className="py-2.5 pr-4 font-medium">Accrual End</th>
                      <th className="py-2.5 pr-4 font-medium">Payment Date</th>
                      <th className="py-2.5 pr-4 font-medium">Stub</th>
                      <th className="py-2.5 font-medium">ICMA Reference</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                    {scheduleQuery.data?.periods.map((p) => (
                      <tr key={p.period_number} className="hover:bg-slate-800/30">
                        <td className="py-2 pr-4 text-slate-400">{p.period_number}</td>
                        <td className="py-2 pr-4 text-slate-200">{p.accrual_start}</td>
                        <td className="py-2 pr-4 text-slate-200">{p.accrual_end}</td>
                        <td className="py-2 pr-4 text-slate-300">{p.payment_date}</td>
                        <td className="py-2 pr-4 font-sans">
                          <Badge variant={p.is_stub ? 'amber' : 'neutral'}>{p.stub_type}</Badge>
                        </td>
                        <td className="py-2 text-slate-400">
                          {p.reference_periods
                            .map((rp) => `${rp.start_date}..${rp.end_date}`)
                            .join(', ') || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  )
}
