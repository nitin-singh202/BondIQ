export type CouponFrequency = 'ANNUAL' | 'SEMIANNUAL' | 'QUARTERLY' | 'MONTHLY'

export type DayCountConvention =
  | 'ACT/360'
  | 'ACT/365_FIXED'
  | 'ACT/ACT_ISDA'
  | 'ACT/ACT_ICMA'
  | '30/360_US'
  | '30E/360'
  | '30E/360_ISDA'

export type BusinessDayConvention =
  | 'UNADJUSTED'
  | 'FOLLOWING'
  | 'MODIFIED_FOLLOWING'
  | 'PRECEDING'
  | 'MODIFIED_PRECEDING'

export type ScheduleGenerationRule = 'FORWARD' | 'BACKWARD'
export type StubPolicy = 'SHORT' | 'LONG'
export type StubType = 'NONE' | 'SHORT_FIRST' | 'LONG_FIRST' | 'SHORT_FINAL' | 'LONG_FINAL'
export type CashFlowType = 'COUPON' | 'PRINCIPAL' | 'COUPON_AND_PRINCIPAL'

export type SourceType =
  | 'OFFICIAL_GOVERNMENT'
  | 'CENTRAL_BANK'
  | 'PUBLIC_DATASET'
  | 'SYNTHETIC_DATASET'
  | 'MANUAL'

export type DataQualityStatus = 'VALID' | 'SUSPECT' | 'INVALID' | 'STALE'
export type YieldSemantics = 'PAR_YIELD' | 'ZERO_RATE' | 'SPOT_RATE'
export type CurveType = 'GOVERNMENT_BENCHMARK' | 'TREASURY_REFERENCE' | 'RISK_FREE_REFERENCE'
export type CurveConstructionMethod = 'DIRECT_PAR_NODES' | 'DIRECT_ZERO_NODES'
export type CompoundingConvention = 'SEMIANNUAL' | 'ANNUAL' | 'CONTINUOUS'
export type InterpolationMethod = 'LINEAR' | 'LINEAR_CONTINUOUS_ZERO'
export type SpreadType = 'Z_SPREAD' | 'I_SPREAD' | 'G_SPREAD'
export type ObservedPriceBasis = 'CLEAN' | 'DIRTY'
export type TenorUnit = 'YEARS' | 'MONTHS'
export type ValueUnit = 'DECIMAL_YIELD' | 'PERCENT_YIELD' | 'BASIS_POINTS'
export type ValuationClassification =
  | 'INDICATIVE_PAR_YIELD_PROXY'
  | 'INDICATIVE_ADDITIVE_SPREAD_PROXY'
  | 'DIRECT_NOMINAL_REFERENCE_YIELD'

export interface HealthResponse {
  status: string
  service: string
  version: string
}

export interface ReadinessResponse {
  status: string
  database: string
}

export interface BondCreateRequest {
  isin?: string | null
  name: string
  currency: string
  face_value: string
  coupon_rate: string
  coupon_frequency: CouponFrequency
  issue_date: string
  maturity_date: string
  day_count_convention: DayCountConvention
  business_day_convention?: BusinessDayConvention
  end_of_month_rule?: boolean
  schedule_generation_rule?: ScheduleGenerationRule
  stub_policy?: StubPolicy
  first_coupon_date?: string | null
  last_coupon_date?: string | null
}

export interface BondResponse {
  bond_id: string
  isin: string | null
  name: string
  currency: string
  face_value: string
  coupon_rate: string
  coupon_frequency: CouponFrequency
  issue_date: string
  maturity_date: string
  day_count_convention: DayCountConvention
  business_day_convention: BusinessDayConvention
  end_of_month_rule: boolean
  schedule_generation_rule: ScheduleGenerationRule
  stub_policy: StubPolicy
  first_coupon_date: string | null
  last_coupon_date: string | null
}

export interface ReferencePeriodResponse {
  start_date: string
  end_date: string
  frequency: CouponFrequency
}

export interface CouponPeriodResponse {
  period_number: number
  accrual_start: string
  accrual_end: string
  contractual_coupon_date: string
  payment_date: string
  is_stub: boolean
  stub_type: StubType
  reference_periods: ReferencePeriodResponse[]
  dates_unadjusted: boolean
}

export interface CouponScheduleResponse {
  bond_id: string
  generation_rule: ScheduleGenerationRule
  end_of_month_rule: boolean
  dates_unadjusted: boolean
  periods: CouponPeriodResponse[]
}

export interface CashFlowItemResponse {
  period_number: number
  accrual_start: string
  accrual_end: string
  payment_date: string
  year_fraction: string
  unrounded_coupon_amount: string
  coupon_amount: string
  principal_amount: string
  total_amount: string
  currency: string
  cash_flow_type: CashFlowType
  dates_unadjusted: boolean
}

export interface CashFlowsResponse {
  bond_id: string
  currency: string
  dates_unadjusted: boolean
  cash_flows: CashFlowItemResponse[]
}

export interface BondPriceRequest {
  bond_id: string
  settlement_date: string
  annual_yield: string
}

export interface BondPriceResponse {
  bond_id: string
  settlement_date: string
  annual_yield: string
  compounding_frequency: CouponFrequency
  dirty_price: string
  clean_price: string
  accrued_interest: string
  currency: string
  future_cash_flow_count: number
}

export interface BondYTMRequest {
  bond_id: string
  settlement_date: string
  dirty_price?: string | null
  clean_price?: string | null
}

export interface BondYTMResponse {
  bond_id: string
  settlement_date: string
  annual_ytm: string
  dirty_price: string
  clean_price: string
  accrued_interest: string
  solver_name: string
  converged: boolean
  iterations: number
  pricing_residual: string
  abs_tolerance: number
  rel_tolerance: number
  currency: string
}

export interface BondRiskRequest {
  bond_id: string
  settlement_date: string
  annual_yield: string
}

export interface BondRiskResponse {
  bond_id: string
  settlement_date: string
  annual_yield: string
  dirty_price: string
  clean_price: string
  macaulay_duration: string
  modified_duration: string
  convexity: string
  dv01: string
  signed_price_change_1bp: string
  currency: string
}

export interface BondAnalyticsResponse {
  price: BondPriceResponse
  risk: BondRiskResponse
}

export interface YieldShiftScenarioInput {
  scenario_id: string
  shift_bps: string
  label?: string | null
}

export interface ScenarioAnalysisRequest {
  bond_id: string
  settlement_date: string
  base_yield: string
  scenarios?: YieldShiftScenarioInput[] | null
}

export interface ScenarioValuationItemResponse {
  scenario_id: string
  shift_bps: string
  label: string | null
  base_yield: string
  scenario_yield: string
  dirty_price: string
  clean_price: string
  accrued_interest: string
  dirty_price_change: string
  clean_price_change: string
  dirty_price_pct_change: string
  clean_price_pct_change: string
  duration_approx_dirty_change: string
  duration_convexity_approx_dirty_change: string
  approximation_error_duration_only: string
  approximation_error_duration_convexity: string
}

export interface ScenarioAnalysisResponse {
  bond_id: string
  settlement_date: string
  currency: string
  base_yield: string
  base_dirty_price: string
  base_clean_price: string
  base_accrued_interest: string
  modified_duration: string
  convexity: string
  dv01: string
  scenarios: ScenarioValuationItemResponse[]
}

export interface SensitivityAnalysisRequest {
  bond_id: string
  settlement_date: string
  base_yield: string
  shift_bps_list?: string[] | null
  min_shift_bps?: string
  max_shift_bps?: string
  step_bps?: string
}

export interface SensitivityPointResponse {
  shift_bps: string
  yield_value: string
  dirty_price: string
  clean_price: string
  accrued_interest: string
  dirty_price_change: string
  clean_price_change: string
  dirty_price_pct_change: string
  clean_price_pct_change: string
  duration_approx_dirty_price: string
  duration_convexity_approx_dirty_price: string
}

export interface SensitivityProfileResponse {
  bond_id: string
  settlement_date: string
  currency: string
  base_yield: string
  base_dirty_price: string
  base_clean_price: string
  base_accrued_interest: string
  modified_duration: string
  convexity: string
  dv01: string
  points: SensitivityPointResponse[]
}

export interface BatchPricingItemInput {
  item_id: string
  bond_id: string
  settlement_date: string
  annual_yield: string
  include_risk_metrics: boolean
}

export interface BatchPricingRequest {
  items: BatchPricingItemInput[]
  use_cache: boolean
}

export interface BatchPricingItemResponse {
  index: number
  item_id: string
  bond_id: string
  status: 'success' | 'error'
  price: BondPriceResponse | null
  risk: BondRiskResponse | null
  error_code: string | null
  error_message: string | null
}

export interface BatchPricingResponse {
  total_items: number
  succeeded_count: number
  failed_count: number
  elapsed_ms: number
  items: BatchPricingItemResponse[]
}

export interface MarketDataSourceInput {
  source_name: string
  source_type: SourceType
  provider: string
  source_url?: string | null
  retrieved_at: string
  data_timestamp: string
  currency: string
  market: string
  dataset_version: string
  description?: string | null
}

export interface MarketDataSourceResponse extends MarketDataSourceInput {
  source_id: string
}

export interface ObservationItemInput {
  instrument_id: string
  instrument_type: string
  observation_date: string
  tenor_value: string
  tenor_unit: TenorUnit
  maturity_date?: string | null
  observed_value: string
  unit: ValueUnit
  currency: string
}

export interface IngestObservationsRequest {
  source: MarketDataSourceInput
  observations: ObservationItemInput[]
  reference_date?: string | null
  max_stale_days?: number
  skip_duplicates?: boolean
}

export interface MarketDataObservationResponse {
  observation_id: string
  source_id: string
  dataset_version: string
  instrument_id: string
  instrument_type: string
  observation_date: string
  tenor_years: string
  maturity_date: string | null
  observed_value: string
  normalized_decimal_value: string
  currency: string
  unit: ValueUnit
  data_timestamp: string
  ingestion_timestamp: string
  quality_status: DataQualityStatus
}

export interface YieldCurveNodeResponse {
  tenor_years: string
  maturity_date: string | null
  yield_decimal: string
  observation_id: string
  source_id: string
}

export interface CreateYieldCurveRequest {
  curve_name: string
  curve_version: string
  currency: string
  market: string
  curve_type: CurveType
  yield_semantics: YieldSemantics
  valuation_date: string
  source_id: string
  observation_ids: string[]
  construction_method: CurveConstructionMethod
  compounding_convention: CompoundingConvention
  day_count_convention: DayCountConvention
}

export interface YieldCurveResponse {
  curve_id: string
  curve_name: string
  curve_version: string
  currency: string
  market: string
  curve_type: CurveType
  yield_semantics: YieldSemantics
  valuation_date: string
  source_id: string
  construction_method: CurveConstructionMethod
  compounding_convention: CompoundingConvention
  day_count_convention: DayCountConvention
  nodes: YieldCurveNodeResponse[]
  created_at: string
}

export interface CurveInterpolateResponse {
  curve_id: string
  curve_version: string
  yield_semantics: YieldSemantics
  target_tenor_years: string
  yield_decimal: string
  unit: ValueUnit
  interpolation_method: InterpolationMethod
  allow_extrapolation: boolean
  currency: string
}

export interface CreateCreditSpreadRequest {
  issuer_or_bond_id: string
  reference_curve_id: string
  observation_date: string
  spread_bps: string
  spread_type: SpreadType
  currency: string
  source_id: string
  data_timestamp: string
  quality_status?: DataQualityStatus
}

export interface CreditSpreadResponse {
  spread_id: string
  issuer_or_bond_id: string
  reference_curve_id: string
  observation_date: string
  spread_bps: string
  spread_decimal: string
  spread_type: SpreadType
  currency: string
  source_id: string
  data_timestamp: string
  quality_status: DataQualityStatus
}

export interface CreateSnapshotRequest {
  valuation_date: string
  curve_ids: string[]
  observation_ids: string[]
}

export interface MarketDataSnapshotResponse {
  snapshot_id: string
  valuation_date: string
  source_ids: string[]
  dataset_versions: string[]
  curve_ids: string[]
  observation_ids: string[]
  quality_summary: Record<string, number>
  created_at: string
}

export interface ValuationProvenanceResponse {
  curve_id: string
  curve_name: string
  curve_version: string
  curve_valuation_date: string
  yield_semantics: YieldSemantics
  compounding_convention: CompoundingConvention
  interpolation_method: InterpolationMethod
  source_id: string
  observation_ids: string[]
  snapshot_id: string | null
  spread_id: string | null
  spread_type: SpreadType | null
  selection_reason: string
}

export interface MarketValuationApiRequest {
  bond_id: string
  settlement_date: string
  valuation_date: string
  snapshot_id?: string | null
  spread_id?: string | null
  expected_spread_type?: SpreadType | null
  market?: string | null
  preferred_curve_type?: CurveType | null
  interpolation_method?: InterpolationMethod
  allow_extrapolation?: boolean
  allow_stale?: boolean
}

export interface HistoricalReplayApiRequest {
  bond_id: string
  settlement_date: string
  valuation_date: string
  snapshot_id: string
  spread_id?: string | null
  expected_spread_type?: SpreadType | null
  market?: string | null
  preferred_curve_type?: CurveType | null
  interpolation_method?: InterpolationMethod
  allow_extrapolation?: boolean
}

export interface MarketComparisonApiRequest extends MarketValuationApiRequest {
  observed_price: string
  observed_currency: string
  price_basis?: ObservedPriceBasis
}

export interface ResolvedMarketYieldResponse {
  bond_id: string
  reference_curve_id: string
  curve_version: string
  curve_valuation_date: string
  interpolated_reference_yield: string
  reference_yield_semantics: YieldSemantics
  interpolation_method: InterpolationMethod
  target_tenor_years: string
  spread_type: SpreadType | null
  spread_bps: string | null
  spread_decimal: string | null
  resolved_market_yield: string
  source_observation_ids: string[]
  snapshot_id: string | null
  data_quality_status: DataQualityStatus
  currency: string
  provenance: ValuationProvenanceResponse
  valuation_classification: ValuationClassification
  warnings: string[]
}

export interface MarketAwareValuationResponse {
  bond_id: string
  valuation_date: string
  settlement_date: string
  snapshot_id: string | null
  resolved_market_yield: ResolvedMarketYieldResponse
  pricing_yield: string
  clean_price: string
  dirty_price: string
  accrued_interest: string
  currency: string
  macaulay_duration: string
  modified_duration: string
  convexity: string
  dv01: string
  provenance: ValuationProvenanceResponse
  valuation_classification: ValuationClassification
  warnings: string[]
}

export interface MarketPriceComparisonResponse {
  bond_id: string
  valuation_date: string
  settlement_date: string
  theoretical_price_basis: ObservedPriceBasis
  observed_price_basis: ObservedPriceBasis
  theoretical_clean_price: string
  theoretical_dirty_price: string
  observed_market_price: string
  price_difference: string
  percentage_difference: string
  yield_used: string
  currency: string
  provenance: ValuationProvenanceResponse
  warnings: string[]
}
