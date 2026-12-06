# BondIQ — Risk Metrics Reference

All risk metrics are computed using the same compounding convention (`nominal annual yield y`, compounded `m` times per year) and cumulative day-count times `t_i` (in years) as the pricing engine.

## 1. Macaulay Duration (years)
Weighted average time to receipt of discounted cash flows:
- `Macaulay Duration = sum(t_i * PV_i) / DirtyPrice`

## 2. Modified Duration (years)
First-order percentage price sensitivity to nominal annual yield `y`:
- `Modified Duration = Macaulay Duration / (1 + y / m)`
- At `y = 0`, `Modified Duration == Macaulay Duration`.

## 3. Convexity (years^2)
Second-order analytical annualized convexity:
- `Convexity = sum(t_i * (t_i + 1 / m) * PV_i) / (DirtyPrice * (1 + y / m)^2)`

## 4. DV01 (currency units per 1 bp)
Monetary price sensitivity to a 1 basis point (`0.0001`) parallel yield shift, evaluated on unrounded dirty prices and rounded to currency precision (`ROUND_HALF_UP`):
- `DV01 = (DirtyPrice(y - 0.0001) - DirtyPrice(y + 0.0001)) / 2` (positive magnitude for conventional bonds)
- `signed_price_change_1bp = (DirtyPrice(y + 0.0001) - DirtyPrice(y - 0.0001)) / 2` (negative for conventional bonds)
