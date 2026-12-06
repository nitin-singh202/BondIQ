# BondIQ — Coupon Schedule Generation

Contractual coupon schedules are generated deterministically by `bondiq.schedule.generate_coupon_schedule(bond)`.

## 1. Unadjusted Contractual Dates
Business-day calendar adjustments (weekends/holidays) are **out of scope** for Milestone 2.
All generated `accrual_start`, `accrual_end`, `contractual_coupon_date`, and `payment_date` values are **unadjusted contractual dates** (`dates_unadjusted = True`). `business_day_convention` is stored as bond metadata only.

## 2. Generation Directions
- **Forward (`FORWARD`):** Steps forward from `issue_date` (or `first_coupon_date` if provided) by `months_per_period` toward `maturity_date`. Any irregular remainder at `maturity_date` becomes a final stub.
- **Backward (`BACKWARD`):** Steps backward from `maturity_date` (or `last_coupon_date` if provided) by `months_per_period` toward `issue_date`. Any irregular remainder at `issue_date` becomes an initial stub.

## 3. Stub Policies (`SHORT` vs `LONG`)
- `StubPolicy.SHORT` (default): Leaves the irregular remainder as a `SHORT_FIRST` or `SHORT_FINAL` period.
- `StubPolicy.LONG`: Merges the irregular remainder with the adjacent regular period into a `LONG_FIRST` or `LONG_FINAL` period. Rejected with `ScheduleGenerationError` if the bond's total life is shorter than one regular period.
- Simultaneous double stubs (`first_coupon_date` and `last_coupon_date` both set) or misaligned explicit coupon dates are explicitly rejected.

## 4. End-of-Month (EOM) Rule
- **`end_of_month_rule = True`:** If the schedule anchor is the last calendar day of its month (e.g., Feb 28 or Jan 31), all subsequent/prior generated dates snap to the last calendar day of each target month (including Feb 29 in leap years).
- **`end_of_month_rule = False`:** Preserves the anchor's day-of-month across all steps from the anchor (clamping only when a target month has fewer days, e.g., Jan 31 -> Feb 29 -> Mar 31 -> Apr 30 without day drift).

## 5. ACT/ACT ICMA Reference Periods
Every `CouponPeriod` carries `reference_periods`:
- **Regular (`NONE`):** `(ReferencePeriod(accrual_start, accrual_end, frequency),)`
- **Short stub:** Single notional regular `ReferencePeriod` anchored to the regular boundary.
- **Long stub:** Contiguous tuple of notional regular `ReferencePeriod`s decomposing the long stub for exact ICMA year-fraction summation.
