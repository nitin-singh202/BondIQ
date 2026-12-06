# BondIQ — Market-Aware Valuation Methodology

## 1. Architecture & Resolution Flow
Market-aware valuation separates market-data resolution from Milestone 3's deterministic pricing engine:
1. **Bond Curve Mapping (`map_bond_to_curve`):** Matches currency, curve type, optional market, and `valuation_date` (or exact `snapshot_id`).
2. **Tenor Calculation:** Remaining maturity tenor in years is `(bond.maturity_date - valuation_date).days / 365`.
3. **Curve Interpolation (`interpolate_yield`):** Evaluates the curve at `target_tenor_years` (`allow_extrapolation=False` by default).
4. **Spread Resolution:** Optionally adds `spread_decimal = spread_bps * 0.0001` (after validating spread currency, curve ID, `VALID` quality, and optional `expected_spread_type`).
5. **Deterministic Pricing (`calculate_bond_analytics`):** Passes unrounded `resolved_market_yield` as nominal annual yield compounded at the bond's coupon frequency into Milestone 3's pricing engine.

## 2. Explicit Conventions & Limitations
- **Par-to-zero bootstrapping is NOT implemented.** `PAR_YIELD` curves are interpolated directly and flagged with an explicit provenance warning.
- **Business-day calendar adjustments are NOT implemented.** Dates are unadjusted contractual dates.
- **Simplified additive spread convention:** `resolved_yield = reference_yield + spread_decimal`. This is **not** a calibrated Z-spread valuation.
- **Compounding compatibility:** `CompoundingConvention.CONTINUOUS` curves are rejected from silent nominal YTM pricing (`IncompatibleMarketConventionError`).
- **Historical Replay:** `replay_historical_valuation` binds strictly to `snapshot.curve_ids` and `snapshot.valuation_date`, never falling back to newer curves or observations.

## 3. API Endpoints
- `POST /api/v1/market-valuation/resolve-yield` — Resolve market reference yield and provenance.
- `POST /api/v1/market-valuation/value` — Resolve yield + run M3 clean/dirty price and risk analytics.
- `POST /api/v1/market-valuation/replay` — Replay valuation strictly from an immutable `snapshot_id`.
- `POST /api/v1/market-valuation/compare` — Compare theoretical clean/dirty price against an optional observed market price (`price_difference = theoretical - observed`).
