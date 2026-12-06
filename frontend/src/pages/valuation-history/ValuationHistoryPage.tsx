import { useState } from 'react'
import { History, Info, Search } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import {
  Badge,
  EmptyState,
  PageHeader,
  Panel,
  inputClass,
  secondaryBtnClass,
} from '../../components/ui/Primitives'
import { getSessionValuations } from '../../features/session/workspaceStore'
import {
  formatCurrency,
  formatPercentFromDecimal,
  shortUuid,
} from '../../utils/format'

export function ValuationHistoryPage() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const records = getSessionValuations()

  const filtered = records.filter((r) => {
    const q = search.trim().toLowerCase()
    if (!q) return true
    return (
      r.bondId.toLowerCase().includes(q) ||
      (r.bondName ?? '').toLowerCase().includes(q) ||
      (r.snapshotId ?? '').toLowerCase().includes(q)
    )
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Valuation History & Replay Log"
        description="Trace executed market-aware valuations and jump directly to deterministic historical snapshot replay."
        badge={<Badge>Session Audit Log</Badge>}
      />

      <div className="flex items-start gap-3 rounded-lg border border-teal-500/25 bg-teal-950/15 p-4 text-xs text-slate-300">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
        <div>
          <span className="font-semibold text-teal-200">Backend Capability Notice:</span> BondIQ
          currently executes market valuations and snapshot replays statelessly via{' '}
          <code className="text-teal-300">POST /api/v1/market-valuation/value</code> and{' '}
          <code className="text-teal-300">/replay</code> without a server-side valuation history
          list endpoint (<code className="text-slate-200">GET /api/v1/market-valuation/history</code>
          ). The table below displays only real backend responses captured during your current
          browser session—no synthetic history is fabricated.
        </div>
      </div>

      <Panel
        title="Session Valuation & Replay Records"
        actions={
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
            <input
              aria-label="Filter valuation history"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search bond or snapshot…"
              className={`${inputClass} w-56 py-1 pl-8 text-xs`}
            />
          </div>
        }
      >
        {filtered.length === 0 ? (
          <EmptyState
            title="No valuation records in this session"
            description="Run a market-aware valuation or historical snapshot replay in Market Intelligence to inspect provenance and replay links here."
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
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-4 font-medium">Timestamp</th>
                  <th className="py-2 pr-4 font-medium">Bond</th>
                  <th className="py-2 pr-4 font-medium">Mode / Snapshot</th>
                  <th className="py-2 pr-4 text-right font-medium">Resolved Yield</th>
                  <th className="py-2 pr-4 text-right font-medium">Clean Price</th>
                  <th className="py-2 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
                {filtered.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/30">
                    <td className="py-2 pr-4 text-slate-400">
                      {new Date(item.recordedAt).toLocaleString()}
                    </td>
                    <td className="py-2 pr-4 font-sans">
                      <div className="font-medium text-slate-200">
                        {item.bondName ?? shortUuid(item.bondId)}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500">{item.bondId}</div>
                    </td>
                    <td className="py-2 pr-4 font-sans">
                      <Badge variant={item.mode === 'historical_replay' ? 'teal' : 'neutral'}>
                        {item.mode === 'historical_replay' ? 'REPLAY' : 'MARKET'}
                      </Badge>
                      <div className="mt-1 font-mono text-[11px] text-slate-400">
                        {item.snapshotId ? `Snap ${shortUuid(item.snapshotId)}` : 'Unpinned'}
                      </div>
                    </td>
                    <td className="py-2 pr-4 text-right text-slate-200">
                      {formatPercentFromDecimal(item.resolvedYield, 4)}
                    </td>
                    <td className="py-2 pr-4 text-right text-teal-300">
                      {formatCurrency(item.cleanPrice, item.currency)}
                    </td>
                    <td className="py-2 text-right font-sans">
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/market?bondId=${item.bondId}&valuationDate=${item.valuationDate}&settlement=${item.settlementDate}${
                              item.snapshotId ? `&snapshotId=${item.snapshotId}` : ''
                            }`,
                          )
                        }
                        className="inline-flex items-center gap-1 text-xs font-medium text-teal-400 hover:text-teal-300"
                      >
                        <History className="h-3.5 w-3.5" />
                        Replay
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
  )
}
