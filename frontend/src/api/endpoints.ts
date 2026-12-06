import { apiRequest } from './client'
import type {
  BatchPricingRequest,
  BatchPricingResponse,
  BondAnalyticsResponse,
  BondCreateRequest,
  BondPriceRequest,
  BondPriceResponse,
  BondResponse,
  BondRiskRequest,
  BondRiskResponse,
  BondYTMRequest,
  BondYTMResponse,
  CashFlowsResponse,
  CouponScheduleResponse,
  CreateCreditSpreadRequest,
  CreateSnapshotRequest,
  CreateYieldCurveRequest,
  CreditSpreadResponse,
  CurveInterpolateResponse,
  HealthResponse,
  HistoricalReplayApiRequest,
  IngestObservationsRequest,
  InterpolationMethod,
  MarketAwareValuationResponse,
  MarketComparisonApiRequest,
  MarketDataObservationResponse,
  MarketDataSnapshotResponse,
  MarketDataSourceResponse,
  MarketPriceComparisonResponse,
  MarketValuationApiRequest,
  ReadinessResponse,
  ResolvedMarketYieldResponse,
  ScenarioAnalysisRequest,
  ScenarioAnalysisResponse,
  SensitivityAnalysisRequest,
  SensitivityProfileResponse,
  YieldCurveNodeResponse,
  YieldCurveResponse,
} from './types'

export const bondiqApi = {
  // System health
  getHealth: (signal?: AbortSignal) => apiRequest<HealthResponse>('/health', { signal }),
  getReadiness: (signal?: AbortSignal) =>
    apiRequest<ReadinessResponse>('/health/ready', { signal }),

  // Bonds
  createBond: (payload: BondCreateRequest) =>
    apiRequest<BondResponse>('/api/v1/bonds', { method: 'POST', body: payload }),
  getBond: (bondId: string, signal?: AbortSignal) =>
    apiRequest<BondResponse>(`/api/v1/bonds/${bondId}`, { signal }),
  getBondSchedule: (bondId: string, signal?: AbortSignal) =>
    apiRequest<CouponScheduleResponse>(`/api/v1/bonds/${bondId}/schedule`, { signal }),
  getBondCashFlows: (bondId: string, signal?: AbortSignal) =>
    apiRequest<CashFlowsResponse>(`/api/v1/bonds/${bondId}/cashflows`, { signal }),

  // Deterministic M3 pricing & risk
  priceBond: (payload: BondPriceRequest) =>
    apiRequest<BondPriceResponse>('/api/v1/pricing/price', { method: 'POST', body: payload }),
  solveYtm: (payload: BondYTMRequest) =>
    apiRequest<BondYTMResponse>('/api/v1/pricing/ytm', { method: 'POST', body: payload }),
  calculateRisk: (payload: BondRiskRequest) =>
    apiRequest<BondRiskResponse>('/api/v1/pricing/risk', { method: 'POST', body: payload }),
  calculateAnalytics: (payload: BondRiskRequest) =>
    apiRequest<BondAnalyticsResponse>('/api/v1/pricing/analytics', {
      method: 'POST',
      body: payload,
    }),
  priceBatch: (payload: BatchPricingRequest) =>
    apiRequest<BatchPricingResponse>('/api/v1/pricing/batch', { method: 'POST', body: payload }),

  // M6 Quantitative analytics
  runScenarios: (payload: ScenarioAnalysisRequest) =>
    apiRequest<ScenarioAnalysisResponse>('/api/v1/analytics/scenarios', {
      method: 'POST',
      body: payload,
    }),
  runSensitivity: (payload: SensitivityAnalysisRequest) =>
    apiRequest<SensitivityProfileResponse>('/api/v1/analytics/sensitivity', {
      method: 'POST',
      body: payload,
    }),

  // M4 Market data & curves
  listSources: (signal?: AbortSignal) =>
    apiRequest<MarketDataSourceResponse[]>('/api/v1/market-data/sources', { signal }),
  listObservations: (
    params?: { currency?: string; quality_status?: string; source_id?: string },
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams()
    if (params?.currency) qs.set('currency', params.currency)
    if (params?.quality_status) qs.set('quality_status', params.quality_status)
    if (params?.source_id) qs.set('source_id', params.source_id)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest<MarketDataObservationResponse[]>(`/api/v1/market-data/observations${suffix}`, {
      signal,
    })
  },
  ingestObservations: (payload: IngestObservationsRequest) =>
    apiRequest<MarketDataObservationResponse[]>('/api/v1/market-data/observations', {
      method: 'POST',
      body: payload,
    }),
  createSnapshot: (payload: CreateSnapshotRequest) =>
    apiRequest<MarketDataSnapshotResponse>('/api/v1/market-data/snapshots', {
      method: 'POST',
      body: payload,
    }),
  getSnapshot: (snapshotId: string, signal?: AbortSignal) =>
    apiRequest<MarketDataSnapshotResponse>(`/api/v1/market-data/snapshots/${snapshotId}`, {
      signal,
    }),

  listCurves: (params?: { currency?: string; market?: string }, signal?: AbortSignal) => {
    const qs = new URLSearchParams()
    if (params?.currency) qs.set('currency', params.currency)
    if (params?.market) qs.set('market', params.market)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest<YieldCurveResponse[]>(`/api/v1/curves${suffix}`, { signal })
  },
  createCurve: (payload: CreateYieldCurveRequest) =>
    apiRequest<YieldCurveResponse>('/api/v1/curves', { method: 'POST', body: payload }),
  getCurve: (curveId: string, signal?: AbortSignal) =>
    apiRequest<YieldCurveResponse>(`/api/v1/curves/${curveId}`, { signal }),
  getCurveNodes: (curveId: string, signal?: AbortSignal) =>
    apiRequest<YieldCurveNodeResponse[]>(`/api/v1/curves/${curveId}/nodes`, { signal }),
  interpolateCurve: (
    curveId: string,
    tenorYears: string,
    method: InterpolationMethod = 'LINEAR',
    allowExtrapolation = false,
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams({
      tenor_years: tenorYears,
      method,
      allow_extrapolation: String(allowExtrapolation),
    })
    return apiRequest<CurveInterpolateResponse>(`/api/v1/curves/${curveId}/interpolate?${qs}`, {
      signal,
    })
  },

  listCreditSpreads: (
    params?: { issuer_or_bond_id?: string; currency?: string; spread_type?: string },
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams()
    if (params?.issuer_or_bond_id) qs.set('issuer_or_bond_id', params.issuer_or_bond_id)
    if (params?.currency) qs.set('currency', params.currency)
    if (params?.spread_type) qs.set('spread_type', params.spread_type)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest<CreditSpreadResponse[]>(`/api/v1/credit-spreads${suffix}`, { signal })
  },
  createCreditSpread: (payload: CreateCreditSpreadRequest) =>
    apiRequest<CreditSpreadResponse>('/api/v1/credit-spreads', { method: 'POST', body: payload }),

  // M5 Market-aware valuation
  resolveYield: (payload: MarketValuationApiRequest) =>
    apiRequest<ResolvedMarketYieldResponse>('/api/v1/market-valuation/resolve-yield', {
      method: 'POST',
      body: payload,
    }),
  valueBondFromMarket: (payload: MarketValuationApiRequest) =>
    apiRequest<MarketAwareValuationResponse>('/api/v1/market-valuation/value', {
      method: 'POST',
      body: payload,
    }),
  replayHistoricalValuation: (payload: HistoricalReplayApiRequest) =>
    apiRequest<MarketAwareValuationResponse>('/api/v1/market-valuation/replay', {
      method: 'POST',
      body: payload,
    }),
  compareMarketValuation: (payload: MarketComparisonApiRequest) =>
    apiRequest<MarketPriceComparisonResponse>('/api/v1/market-valuation/compare', {
      method: 'POST',
      body: payload,
    }),
}
