import type { BondResponse, MarketAwareValuationResponse } from '../../api/types'

const BONDS_KEY = 'bondiq.known_bonds.v1'
const SNAPSHOTS_KEY = 'bondiq.known_snapshots.v1'
const ACTIVE_BOND_KEY = 'bondiq.active_bond_id.v1'
const ACTIVE_SETTLE_KEY = 'bondiq.active_settlement.v1'
const ACTIVE_YIELD_KEY = 'bondiq.active_yield.v1'
const SESSION_VALUATIONS_KEY = 'bondiq.session_valuations.v1'

export interface SessionValuationRecord {
  id: string
  recordedAt: string
  mode: 'market_valuation' | 'historical_replay'
  bondId: string
  bondName?: string
  valuationDate: string
  settlementDate: string
  snapshotId: string | null
  cleanPrice: string
  dirtyPrice: string
  resolvedYield: string
  currency: string
  classification: string
  response: MarketAwareValuationResponse
}

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}

function writeJson(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // Ignore storage quota issues
  }
}

export function getKnownBonds(): BondResponse[] {
  return readJson<BondResponse[]>(BONDS_KEY, [])
}

export function saveKnownBond(bond: BondResponse): BondResponse[] {
  const existing = getKnownBonds().filter((b) => b.bond_id !== bond.bond_id)
  const updated = [bond, ...existing].slice(0, 50)
  writeJson(BONDS_KEY, updated)
  return updated
}

export function getKnownSnapshotIds(): string[] {
  return readJson<string[]>(SNAPSHOTS_KEY, [])
}

export function saveKnownSnapshotId(snapshotId: string): string[] {
  const existing = getKnownSnapshotIds().filter((id) => id !== snapshotId)
  const updated = [snapshotId, ...existing].slice(0, 30)
  writeJson(SNAPSHOTS_KEY, updated)
  return updated
}

export function getActivePricingContext(): {
  bondId: string
  settlementDate: string
  annualYield: string
} {
  return {
    bondId: readJson<string>(ACTIVE_BOND_KEY, ''),
    settlementDate: readJson<string>(ACTIVE_SETTLE_KEY, '2024-06-10'),
    annualYield: readJson<string>(ACTIVE_YIELD_KEY, '0.055'),
  }
}

export function saveActivePricingContext(ctx: {
  bondId?: string
  settlementDate?: string
  annualYield?: string
}): void {
  if (ctx.bondId !== undefined) writeJson(ACTIVE_BOND_KEY, ctx.bondId)
  if (ctx.settlementDate !== undefined) writeJson(ACTIVE_SETTLE_KEY, ctx.settlementDate)
  if (ctx.annualYield !== undefined) writeJson(ACTIVE_YIELD_KEY, ctx.annualYield)
}

export function getSessionValuations(): SessionValuationRecord[] {
  return readJson<SessionValuationRecord[]>(SESSION_VALUATIONS_KEY, [])
}

export function recordSessionValuation(
  mode: 'market_valuation' | 'historical_replay',
  res: MarketAwareValuationResponse,
  bondName?: string,
): SessionValuationRecord[] {
  const entry: SessionValuationRecord = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    recordedAt: new Date().toISOString(),
    mode,
    bondId: res.bond_id,
    bondName,
    valuationDate: res.valuation_date,
    settlementDate: res.settlement_date,
    snapshotId: res.snapshot_id,
    cleanPrice: res.clean_price,
    dirtyPrice: res.dirty_price,
    resolvedYield: res.pricing_yield,
    currency: res.currency,
    classification: res.valuation_classification,
    response: res,
  }
  const updated = [entry, ...getSessionValuations()].slice(0, 50)
  writeJson(SESSION_VALUATIONS_KEY, updated)
  return updated
}
