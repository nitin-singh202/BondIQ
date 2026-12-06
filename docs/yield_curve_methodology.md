# BondIQ — Yield Curve Methodology

## 1. Par Yields vs Zero-Coupon / Spot Rates
BondIQ explicitly tags every `ReferenceYieldCurve` with `YieldSemantics` (`PAR_YIELD`, `ZERO_RATE`, `SPOT_RATE`) and `CurveConstructionMethod` (`DIRECT_PAR_NODES`, `DIRECT_ZERO_NODES`):
- Government par-yield curves are labeled `PAR_YIELD` and are **not** treated as zero-coupon spot rates.
- Bootstrapping par yields to zero rates is not implemented in Milestone 4; `DIRECT_ZERO_NODES` is reserved for curves whose input observations are already zero/spot rates.

## 2. Curve Construction Rules
- Only `DataQualityStatus.VALID` observations matching the curve's `currency` and `valuation_date` are accepted.
- Duplicate maturities or tenors are rejected (`CurveConstructionError`).
- Nodes are sorted strictly ascending by `maturity_date` and `tenor_years`.
- Curves are immutable once persisted; updates create a new `curve_version`.

## 3. Interpolation & Extrapolation Policy
- **`LINEAR`:** Linear interpolation between adjacent nodes `(t1, y1)` and `(t2, y2)`.
- **`LINEAR_CONTINUOUS_ZERO`:** Linear interpolation of `r(t) * t`; **restricted** to `ZERO_RATE` / `SPOT_RATE` curves and explicitly rejected on `PAR_YIELD` curves.
- **Extrapolation:** Disabled by default (`allow_extrapolation=False`). Requests outside `[min_tenor, max_tenor]` raise `InterpolationError` (HTTP 422) unless `allow_extrapolation=True` is explicitly passed (flat extrapolation).

## 4. Credit Spreads & Limitations
- `1 bp = 0.0001` decimal yield.
- Spreads are tagged as `Z_SPREAD`, `I_SPREAD`, or `G_SPREAD`.
- `resolve_market_reference_yield` computes `all_in_yield = reference_yield + spread_decimal` as an explicit input to the Milestone 3 pricing engine. This additive spread is a simple reference-yield + spread convention and is **not** a full Z-spread calibration.
