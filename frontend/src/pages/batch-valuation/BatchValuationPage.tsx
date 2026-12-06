import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import {
  Activity,
  Calculator,
  Download,
  Play,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { bondiqApi } from '../../api/endpoints'
import type { BatchPricingItemInput, BatchPricingResponse } from '../../api/types'
import { useToast } from '../../components/feedback/toastContext'
import {
  Badge,
  EmptyState,
  ErrorState,
  MetricCard,
  PageHeader,
  Panel,
  inputClass,
  primaryBtnClass,
  secondaryBtnClass,
} from '../../components/ui/Primitives'
import { getKnownBonds } from '../../features/session/workspaceStore'
import {
  formatCurrency,
  formatDecimal,
  formatPercentFromDecimal,
  shortUuid,
} from '../../utils/format'

const MAX_BATCH_SIZE = 1000

export function BatchValuationPage() {
  const navigate = useNavigate()
  const { pushToast } = useToast()
  const knownBonds = getKnownBonds()

  const [items, setItems] = useState<BatchPricingItemInput[]>(() =>
    knownBonds.length > 0
      ? knownBonds.slice(0, 3).map((b, idx) => ({
          item_id: `batch-${idx + 1}`,
          bond_id: b.bond_id,
          settlement_date: '2024-06-10',
          annual_yield: '0.055',
          include_risk_metrics: true,
        }))
      : [
          {
            item_id: 'batch-1',
            bond_id: '',
            settlement_date: '2024-06-10',
            annual_yield: '0.055',
            include_risk_metrics: true,
          },
        ],
  )
  const [useCache, setUseCache] = useState<boolean>(true)
  const [result, setResult] = useState<BatchPricingResponse | null>(null)
  const [batchError, setBatchError] = useState<string | null>(null)

  const [searchTerm, setSearchTerm] = useState<string>('')
  const [statusFilter, setStatusFilter] = useState<'all' | 'success' | 'error'>('all')
  const [sortBy, setSortBy] = useState<'index' | 'clean_price' | 'dirty_price'>('index')

  const batchMutation = useMutation({
    mutationFn: bondiqApi.priceBatch,
    onSuccess: (res) => {
      setResult(res)
      setBatchError(null)
      pushToast({
        type: res.failed_count > 0 ? 'info' : 'success',
        title: 'Batch pricing finished',
        message: `${res.succeeded_count}/${res.total_items} succeeded in ${res.elapsed_ms.toFixed(1)} ms`,
      })
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'Batch pricing failed'
      setBatchError(msg)
      pushToast({ type: 'error', title: 'Batch pricing failed', message: msg })
    },
  })

  const addRow = () => {
    if (items.length >= MAX_BATCH_SIZE) return
    setItems((prev) => [
      ...prev,
      {
        item_id: `batch-${prev.length + 1}`,
        bond_id: knownBonds[0]?.bond_id ?? '',
        settlement_date: '2024-06-10',
        annual_yield: '0.055',
        include_risk_metrics: true,
      },
    ])
  }

  const removeRow = (idx: number) => {
    setItems((prev) => prev.filter((_, i) => i !== idx))
  }

  const updateRow = (idx: number, patch: Partial<BatchPricingItemInput>) => {
    setItems((prev) => prev.map((row, i) => (i === idx ? { ...row, ...patch } : row)))
  }

  const handleRunBatch = (e: React.FormEvent) => {
    e.preventDefault()
    if (items.length === 0) {
      setBatchError('Add at least one item to run batch pricing.')
      return
    }
    if (items.length > MAX_BATCH_SIZE) {
      setBatchError(`Batch size (${items.length}) exceeds backend limit (${MAX_BATCH_SIZE}).`)
      return
    }
    for (const item of items) {
      if (!item.item_id.trim() || !item.bond_id.trim()) {
        setBatchError('Every item requires a non-empty Item ID and Bond UUID.')
        return
      }
      if (Number.isNaN(Number(item.annual_yield))) {
        setBatchError(`Invalid yield on item "${item.item_id}".`)
        return
      }
    }
    setBatchError(null)
    batchMutation.mutate({ items, use_cache: useCache })
  }

  const filteredItems = useMemo(() => {
    if (!result) return []
    const q = searchTerm.trim().toLowerCase()
    const list = result.items.filter((row) => {
      if (statusFilter !== 'all' && row.status !== statusFilter) return false
      if (
        q &&
        !row.item_id.toLowerCase().includes(q) &&
        !row.bond_id.toLowerCase().includes(q)
      ) {
        return false
      }
      return true
    })
    return [...list].sort((a, b) => {
      if (sortBy === 'index') return a.index - b.index
      const valA = Number(a.price?.[sortBy] ?? -Infinity)
      const valB = Number(b.price?.[sortBy] ?? -Infinity)
      return valB - valA
    })
  }, [result, searchTerm, statusFilter, sortBy])

  const handleExportCsv = () => {
    if (!result) return
    const header = [
      'index',
      'item_id',
      'bond_id',
      'status',
      'clean_price',
      'dirty_price',
      'annual_yield',
      'modified_duration',
      'dv01',
      'currency',
      'error_code',
      'error_message',
    ]
    const rows = filteredItems.map((r) => [
      r.index,
      r.item_id,
      r.bond_id,
      r.status,
      r.price?.clean_price ?? '',
      r.price?.dirty_price ?? '',
      r.price?.annual_yield ?? '',
      r.risk?.modified_duration ?? '',
      r.risk?.dv01 ?? '',
      r.price?.currency ?? '',
      r.error_code ?? '',
      r.error_message ?? '',
    ])
    const csv = [header, ...rows]
      .map((line) => line.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'bondiq-batch-valuation.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Batch Valuation Workspace"
        description="Deterministic multi-bond pricing with bounded schedule caching, single-query DB loading, and per-item error isolation."
        badge={<Badge variant="teal">Max {MAX_BATCH_SIZE} Items / Request</Badge>}
      />

      <Panel
        title="Batch Request Builder"
        subtitle={`${items.length} / ${MAX_BATCH_SIZE} items configured`}
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={useCache}
                onChange={(e) => setUseCache(e.target.checked)}
              />
              Enable Bounded Schedule Cache
            </label>
            <button type="button" onClick={addRow} className={secondaryBtnClass}>
              <Plus className="h-3.5 w-3.5" />
              Add Row
            </button>
          </div>
        }
      >
        <form onSubmit={handleRunBatch} className="space-y-4">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-3 font-medium">Item ID</th>
                  <th className="py-2 pr-3 font-medium">Bond UUID</th>
                  <th className="py-2 pr-3 font-medium">Settlement Date</th>
                  <th className="py-2 pr-3 font-medium">Annual Yield</th>
                  <th className="py-2 pr-3 font-medium">Risk Metrics</th>
                  <th className="py-2 text-right font-medium">Remove</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {items.map((row, idx) => (
                  <tr key={idx}>
                    <td className="py-2 pr-3">
                      <input
                        aria-label={`Item ID ${idx + 1}`}
                        value={row.item_id}
                        onChange={(e) => updateRow(idx, { item_id: e.target.value })}
                        className={`${inputClass} w-28 py-1.5 font-mono text-xs`}
                      />
                    </td>
                    <td className="py-2 pr-3">
                      <div className="flex gap-1.5">
                        <input
                          aria-label={`Bond UUID ${idx + 1}`}
                          value={row.bond_id}
                          onChange={(e) => updateRow(idx, { bond_id: e.target.value })}
                          placeholder="Bond UUID…"
                          className={`${inputClass} min-w-[210px] py-1.5 font-mono text-xs`}
                        />
                        {knownBonds.length > 0 ? (
                          <select
                            aria-label={`Select known bond ${idx + 1}`}
                            value={row.bond_id}
                            onChange={(e) => updateRow(idx, { bond_id: e.target.value })}
                            className={`${inputClass} w-36 py-1.5 text-xs`}
                          >
                            <option value="">Pick bond…</option>
                            {knownBonds.map((b) => (
                              <option key={b.bond_id} value={b.bond_id}>
                                {b.name}
                              </option>
                            ))}
                          </select>
                        ) : null}
                      </div>
                    </td>
                    <td className="py-2 pr-3">
                      <input
                        aria-label={`Settlement date ${idx + 1}`}
                        type="date"
                        value={row.settlement_date}
                        onChange={(e) => updateRow(idx, { settlement_date: e.target.value })}
                        className={`${inputClass} w-36 py-1.5 text-xs`}
                      />
                    </td>
                    <td className="py-2 pr-3">
                      <input
                        aria-label={`Yield ${idx + 1}`}
                        value={row.annual_yield}
                        onChange={(e) => updateRow(idx, { annual_yield: e.target.value })}
                        className={`${inputClass} w-24 py-1.5 font-mono text-xs`}
                      />
                    </td>
                    <td className="py-2 pr-3">
                      <input
                        aria-label={`Include risk ${idx + 1}`}
                        type="checkbox"
                        checked={row.include_risk_metrics}
                        onChange={(e) =>
                          updateRow(idx, { include_risk_metrics: e.target.checked })
                        }
                      />
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        aria-label={`Remove row ${idx + 1}`}
                        onClick={() => removeRow(idx)}
                        disabled={items.length <= 1}
                        className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-rose-400 disabled:opacity-30"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {batchError ? <ErrorState message={batchError} /> : null}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={batchMutation.isPending}
              className={primaryBtnClass}
            >
              <Play className="h-4 w-4" />
              {batchMutation.isPending ? 'Pricing Batch…' : `Run Batch (${items.length} items)`}
            </button>
          </div>
        </form>
      </Panel>

      {result ? (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard label="Total Submitted" value={String(result.total_items)} />
            <MetricCard
              label="Succeeded"
              value={String(result.succeeded_count)}
              tone="positive"
            />
            <MetricCard
              label="Failed (Isolated)"
              value={String(result.failed_count)}
              tone={result.failed_count > 0 ? 'negative' : 'neutral'}
            />
            <MetricCard
              label="Backend Elapsed"
              value={`${formatDecimal(result.elapsed_ms, 2)} ms`}
              tone="accent"
            />
          </div>

          <Panel
            title="Batch Results"
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
                  <input
                    aria-label="Search batch results"
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    placeholder="Search item / bond…"
                    className={`${inputClass} w-44 py-1 pl-8 text-xs`}
                  />
                </div>
                <select
                  aria-label="Filter status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value as typeof statusFilter)}
                  className={`${inputClass} w-32 py-1 text-xs`}
                >
                  <option value="all">All Status</option>
                  <option value="success">Succeeded</option>
                  <option value="error">Errors Only</option>
                </select>
                <select
                  aria-label="Sort results"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
                  className={`${inputClass} w-36 py-1 text-xs`}
                >
                  <option value="index">Input Order</option>
                  <option value="clean_price">Clean Price ↓</option>
                  <option value="dirty_price">Dirty Price ↓</option>
                </select>
                <button type="button" onClick={handleExportCsv} className={secondaryBtnClass}>
                  <Download className="h-3.5 w-3.5" />
                  Export CSV
                </button>
              </div>
            }
          >
            {filteredItems.length === 0 ? (
              <EmptyState
                title="No matching rows"
                description="Adjust the status or search filter to view batch results."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2 pr-3 font-medium">Item</th>
                      <th className="py-2 pr-3 font-medium">Bond ID</th>
                      <th className="py-2 pr-3 font-medium">Status</th>
                      <th className="py-2 pr-3 text-right font-medium">Clean Price</th>
                      <th className="py-2 pr-3 text-right font-medium">Dirty Price</th>
                      <th className="py-2 pr-3 text-right font-medium">Yield</th>
                      <th className="py-2 pr-3 text-right font-medium">Mod Dur / DV01</th>
                      <th className="py-2 text-right font-medium">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                    {filteredItems.map((row) => (
                      <tr key={row.index} className="hover:bg-slate-800/30">
                        <td className="py-2 pr-3 font-semibold text-slate-200">{row.item_id}</td>
                        <td className="py-2 pr-3 text-slate-400">{shortUuid(row.bond_id)}</td>
                        <td className="py-2 pr-3 font-sans">
                          {row.status === 'success' ? (
                            <Badge variant="emerald">SUCCESS</Badge>
                          ) : (
                            <div className="space-y-0.5">
                              <Badge variant="rose">{row.error_code ?? 'ERROR'}</Badge>
                              <div className="max-w-xs text-[11px] text-rose-300">
                                {row.error_message}
                              </div>
                            </div>
                          )}
                        </td>
                        <td className="py-2 pr-3 text-right text-teal-300">
                          {row.price ? formatCurrency(row.price.clean_price, row.price.currency) : '—'}
                        </td>
                        <td className="py-2 pr-3 text-right text-slate-200">
                          {row.price ? formatCurrency(row.price.dirty_price, row.price.currency) : '—'}
                        </td>
                        <td className="py-2 pr-3 text-right text-slate-300">
                          {row.price ? formatPercentFromDecimal(row.price.annual_yield, 3) : '—'}
                        </td>
                        <td className="py-2 pr-3 text-right text-slate-300">
                          {row.risk
                            ? `${formatDecimal(row.risk.modified_duration, 3)} / ${formatCurrency(row.risk.dv01, row.risk.currency)}`
                            : '—'}
                        </td>
                        <td className="py-2 text-right font-sans">
                          {row.status === 'success' && row.price ? (
                            <div className="inline-flex gap-2">
                              <button
                                type="button"
                                title="Open in Bond Pricing"
                                onClick={() =>
                                  navigate(
                                    `/pricing?bondId=${row.bond_id}&settlement=${row.price!.settlement_date}&yield=${row.price!.annual_yield}`,
                                  )
                                }
                                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-teal-300"
                              >
                                <Calculator className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                title="Open in Risk Lab"
                                onClick={() =>
                                  navigate(
                                    `/risk?bondId=${row.bond_id}&settlement=${row.price!.settlement_date}&yield=${row.price!.annual_yield}`,
                                  )
                                }
                                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-teal-300"
                              >
                                <Activity className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          ) : (
                            '—'
                          )}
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
    </div>
  )
}
