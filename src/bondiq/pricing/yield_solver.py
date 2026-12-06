"""Safeguarded numerical Yield-to-Maturity (YTM) solver using SciPy brentq."""

from datetime import date
from decimal import Decimal

from scipy.optimize import brentq

from bondiq.cashflows import generate_cash_flows, quantize_monetary
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.pricing.accrued_interest import calculate_accrued_interest
from bondiq.pricing.discounting import compute_future_cash_flow_times
from bondiq.pricing.exceptions import YieldSolverError
from bondiq.pricing.result import YieldSolveResult
from bondiq.schedule import generate_coupon_schedule


def _validate_target_price(value: Decimal, field_name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise YieldSolverError(f"{field_name} must be a Decimal, got {type(value).__name__}")
    if not value.is_finite() or value <= Decimal("0"):
        raise YieldSolverError(f"{field_name} must be finite and > 0, got {value}")
    return value


def solve_ytm(
    bond: BondInstrument,
    settlement_date: date,
    *,
    dirty_price: Decimal | None = None,
    clean_price: Decimal | None = None,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
    abs_tolerance: float = 1e-10,
    rel_tolerance: float = 1e-10,
    max_iterations: int = 100,
) -> YieldSolveResult:
    """Solve for nominal annual YTM compounded at the bond's coupon frequency."""
    if (dirty_price is None) == (clean_price is None):
        raise YieldSolverError("Specify exactly one of dirty_price or clean_price")

    resolved_schedule = schedule or generate_coupon_schedule(bond)
    resolved_cash_flows = cash_flows or generate_cash_flows(bond, resolved_schedule)
    accrued_res = calculate_accrued_interest(
        bond, settlement_date, schedule=resolved_schedule, cash_flows=resolved_cash_flows
    )

    if dirty_price is not None:
        target_dirty_dec = _validate_target_price(dirty_price, "dirty_price")
        target_clean_dec = target_dirty_dec - accrued_res.accrued_interest
    else:
        assert clean_price is not None
        target_clean_dec = _validate_target_price(clean_price, "clean_price")
        target_dirty_dec = target_clean_dec + accrued_res.unrounded_accrued_interest

    target_dirty_f = float(target_dirty_dec)
    if target_dirty_f <= 0.0:
        raise YieldSolverError(
            f"Implied dirty price ({target_dirty_dec}) must be strictly positive"
        )

    cf_times = compute_future_cash_flow_times(
        bond, resolved_schedule, resolved_cash_flows, settlement_date
    )
    if not cf_times:
        raise YieldSolverError("No future cash flows remain after settlement_date")

    m = bond.coupon_frequency.payments_per_year
    amounts_and_periods = [
        (float(cf.unrounded_coupon_amount + cf.principal_amount), m * t) for cf, t in cf_times
    ]

    def objective(y: float) -> float:
        base = 1.0 + y / m
        if base <= 0.0:
            raise YieldSolverError("Yield stepped outside valid compounding domain")
        pv_sum = sum(amt * (base ** (-n)) for amt, n in amounts_and_periods)
        return pv_sum - target_dirty_f

    low_candidates = [-0.5, -0.9, -m + 1e-2, -m + 1e-4, -m + 1e-6]
    high_candidates = [0.5, 1.0, 2.0, 5.0, 10.0, 50.0, 100.0]

    low = next((c for c in low_candidates if c > -m and objective(c) >= 0.0), None)
    high = next((c for c in high_candidates if objective(c) <= 0.0), None)

    if low is None or high is None:
        raise YieldSolverError(
            f"Failed to bracket YTM root for target dirty price {target_dirty_dec}"
        )

    ytm_float, root_result = brentq(
        objective,
        low,
        high,
        xtol=abs_tolerance,
        rtol=rel_tolerance,
        maxiter=max_iterations,
        full_output=True,
    )

    if not root_result.converged:
        raise YieldSolverError(
            f"YTM solver did not converge within {max_iterations} iterations"
        )

    residual = Decimal(str(objective(ytm_float)))
    ytm_dec = Decimal(str(ytm_float)).quantize(Decimal("1e-10"))

    return YieldSolveResult(
        bond_id=bond.bond_id,
        settlement_date=settlement_date,
        annual_ytm=ytm_dec,
        dirty_price=quantize_monetary(target_dirty_dec, bond.currency),
        clean_price=quantize_monetary(target_clean_dec, bond.currency),
        accrued_interest=accrued_res.accrued_interest,
        solver_name="scipy.optimize.brentq",
        converged=True,
        iterations=int(root_result.iterations),
        pricing_residual=residual,
        abs_tolerance=abs_tolerance,
        rel_tolerance=rel_tolerance,
        currency=bond.currency,
    )
