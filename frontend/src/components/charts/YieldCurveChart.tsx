import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { YieldCurveResponse } from '../../api/types'

export function YieldCurveChart({
  curve,
  height = 280,
}: {
  curve: YieldCurveResponse
  height?: number
}) {
  const data = [...curve.nodes]
    .sort((a, b) => Number(a.tenor_years) - Number(b.tenor_years))
    .map((node) => ({
      tenorYears: Number(node.tenor_years),
      yieldPct: Number(node.yield_decimal) * 100,
      yieldDecimal: node.yield_decimal,
      maturityDate: node.maturity_date,
      observationId: node.observation_id,
    }))

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
          <defs>
            <linearGradient id="bondiqCurveFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#14b8a6" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#14b8a6" stopOpacity={0.0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis
            dataKey="tenorYears"
            type="number"
            domain={['dataMin', 'dataMax']}
            tickFormatter={(v) => `${v}Y`}
            stroke="#64748b"
            tick={{ fontSize: 11, fill: '#94a3b8' }}
          />
          <YAxis
            tickFormatter={(v) => `${Number(v).toFixed(2)}%`}
            stroke="#64748b"
            tick={{ fontSize: 11, fill: '#94a3b8' }}
            width={62}
            domain={['auto', 'auto']}
          />
          <Tooltip
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const pt = payload[0].payload as (typeof data)[number]
              return (
                <div className="rounded-md border border-slate-700 bg-[#0b1120] px-3 py-2 text-xs shadow-xl">
                  <div className="font-semibold text-slate-100">
                    Tenor: {pt.tenorYears.toFixed(2)}Y
                  </div>
                  <div className="mt-1 font-mono text-teal-300 tabular-nums">
                    Yield: {pt.yieldPct.toFixed(4)}%
                  </div>
                  {pt.maturityDate ? (
                    <div className="mt-0.5 text-slate-400">Maturity: {pt.maturityDate}</div>
                  ) : null}
                </div>
              )
            }}
          />
          <Area
            type="monotone"
            dataKey="yieldPct"
            stroke="#14b8a6"
            strokeWidth={2}
            fill="url(#bondiqCurveFill)"
            dot={{ r: 3.5, fill: '#14b8a6', stroke: '#0f172a', strokeWidth: 1.5 }}
            activeDot={{ r: 5, fill: '#2dd4bf' }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
