# BondIQ — Pricing Methodology

## 1. Scope
BondIQ's Milestone 3 pricing engine prices **fixed-rate, bullet, non-amortizing bonds** (including zero-coupon bonds) using unadjusted contractual schedule dates from Milestone 2.

## 2. Yield Convention
Yields are quoted as **nominal annual yields** compounded at the bond's contractual coupon frequency (`m = payments_per_year`: 1, 2, 4, or 12). The compounding factor `(1 + y / m)` must be strictly positive (`y > -m`).

## 3. Settlement Date Behavior
- `settlement_date` must satisfy `issue_date <= settlement_date < maturity_date`.
- Only cash flows with `payment_date > settlement_date` are discounted.
- When `settlement_date` falls on a contractual coupon date (`settlement_date == accrual_start`), accrued interest is `0` and that coupon is excluded from future cash flows (preventing double counting).

## 4. Accrued Interest
For `settlement_date` in `[accrual_start, accrual_end)`:
- `yf_accrued = year_fraction(accrual_start, settlement_date, convention, reference_periods, maturity_date)`
- `unrounded_accrued = face_value * coupon_rate * yf_accrued`
- `accrued_interest = quantize_monetary(unrounded_accrued, currency)` (using `ROUND_HALF_UP`).
- Zero-coupon bonds (`coupon_rate == 0`) always have zero accrued interest.

## 5. Discounting & Clean/Dirty Price
For each future cash flow `i` at cumulative year time `t_i` from `settlement_date` (computed by summing `year_fraction` across the remaining partial period and subsequent full/stub periods):
- `PV_i = CashFlow_i / (1 + y / m)^(m * t_i)`
- `unrounded_dirty_price = sum(PV_i)`
- `dirty_price = quantize_monetary(unrounded_dirty_price, currency)`
- `clean_price = dirty_price - accrued_interest` (preserving `Dirty = Clean + Accrued` after rounding).

## 6. Yield-to-Maturity (YTM) Solver
`solve_ytm` uses `scipy.optimize.brentq` on `f(y) = sum(PV_i(y)) - target_dirty_price` with safeguarded bracket construction over `(-m, 100.0]`, `xtol=1e-10`, `rtol=1e-10`, `maxiter=100`. Unbracketed or non-convergent cases raise `YieldSolverError`.
