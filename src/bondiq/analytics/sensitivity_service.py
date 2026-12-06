"""Price-yield sensitivity grid analytics service."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from bondiq.analytics.domain import (
    SensitivityPoint,
    SensitivityProfileResult,
    validate_finite_decimal,
)
from bondiq.analytics.exceptions import SensitivityValidationError
from bondiq.analytics.performance import get_cached_schedule_and_cash_flows
from bondiq.domain import BondDomainError, BondInstrument
from bondiq.pricing import calculate_risk_metrics, price_bond

_BPS_DIVISOR = Decimal("10000")
_HUNDRED = Decimal("100")
_HALF = Decimal("0.5")

DEFAULT_MAX_SENSITIVITY_POINTS = 201


def build_sensitivity_shifts(
    *,
    shift_bps_list: Sequence[Decimal] | None = None,
    min_shift_bps: Decimal = Decimal("-200"),
    max_shift_bps: Decimal = Decimal("200"),
    step_bps: Decimal = Decimal("25"),
    max_points: int = DEFAULT_MAX_SENSITIVITY_POINTS,
) -> tuple[Decimal, ...]:
    """Build and validate a deterministic list of yield shifts in basis points."""
    if shift_bps_list is not None:
        if not shift_bps_list:
            raise SensitivityValidationError("shift_bps_list must not be empty")
        if len(shift_bps_list) > max_points:
            raise SensitivityValidationError(
                f"shift_bps_list length ({len(shift_bps_list)}) exceeds max_points ({max_points})"
            )
        validated = [validate_finite_decimal(s, "shift_bps") for s in shift_bps_list]
        return tuple(validated)

    validate_finite_decimal(min_shift_bps, "min_shift_bps")
    validate_finite_decimal(max_shift_bps, "max_shift_bps")
    validate_finite_decimal(step_bps, "step_bps")

    if step_bps <= 0:
        raise SensitivityValidationError("step_bps must be strictly positive")
    if min_shift_bps > max_shift_bps:
        raise SensitivityValidationError("min_shift_bps must be <= max_shift_bps")

    shifts: list[Decimal] = []
    current = min_shift_bps
    while current <= max_shift_bps:
        shifts.append(current)
        if len(shifts) > max_points:
            raise SensitivityValidationError(
                f"Sensitivity grid exceeds maximum allowed points ({max_points})"
            )
        current = current + step_bps
    return tuple(shifts)


def compute_price_yield_sensitivity(
    bond: BondInstrument,
    settlement_date: date,
    base_yield: Decimal,
    *,
    shift_bps_list: Sequence[Decimal] | None = None,
    min_shift_bps: Decimal = Decimal("-200"),
    max_shift_bps: Decimal = Decimal("200"),
    step_bps: Decimal = Decimal("25"),
    max_points: int = DEFAULT_MAX_SENSITIVITY_POINTS,
) -> SensitivityProfileResult:
    """Compute a price-yield sensitivity profile around base_yield using M3 pricing."""
    validate_finite_decimal(base_yield, "base_yield")
    shifts = build_sensitivity_shifts(
        shift_bps_list=shift_bps_list,
        min_shift_bps=min_shift_bps,
        max_shift_bps=max_shift_bps,
        step_bps=step_bps,
        max_points=max_points,
    )

    schedule, cash_flows = get_cached_schedule_and_cash_flows(bond)
    try:
        base_price = price_bond(
            bond,
            settlement_date,
            base_yield,
            schedule=schedule,
            cash_flows=cash_flows,
        )
        base_risk = calculate_risk_metrics(
            bond,
            settlement_date,
            base_yield,
            schedule=schedule,
            cash_flows=cash_flows,
        )
    except BondDomainError as exc:
        raise SensitivityValidationError(f"Base valuation failed: {exc}") from exc

    p0_dirty = base_price.dirty_price
    p0_clean = base_price.clean_price
    mod_dur = base_risk.modified_duration
    conv = base_risk.convexity

    points: list[SensitivityPoint] = []
    for shift_bps in shifts:
        dy = shift_bps / _BPS_DIVISOR
        y_val = base_yield + dy
        try:
            repriced = price_bond(
                bond,
                settlement_date,
                y_val,
                schedule=schedule,
                cash_flows=cash_flows,
            )
        except BondDomainError as exc:
            raise SensitivityValidationError(
                f"Sensitivity point at shift={shift_bps} bps (yield={y_val}) is invalid: {exc}"
            ) from exc

        dirty_change = repriced.dirty_price - p0_dirty
        clean_change = repriced.clean_price - p0_clean
        dirty_pct = (dirty_change / p0_dirty) * _HUNDRED if p0_dirty != 0 else Decimal("0")
        clean_pct = (clean_change / p0_clean) * _HUNDRED if p0_clean != 0 else Decimal("0")

        dur_approx_dirty = p0_dirty + (-mod_dur * p0_dirty * dy)
        dur_conv_approx_dirty = p0_dirty + ((-mod_dur * dy + _HALF * conv * dy * dy) * p0_dirty)

        points.append(
            SensitivityPoint(
                shift_bps=shift_bps,
                yield_value=y_val,
                dirty_price=repriced.dirty_price,
                clean_price=repriced.clean_price,
                accrued_interest=repriced.accrued_interest,
                dirty_price_change=dirty_change,
                clean_price_change=clean_change,
                dirty_price_pct_change=dirty_pct,
                clean_price_pct_change=clean_pct,
                duration_approx_dirty_price=dur_approx_dirty,
                duration_convexity_approx_dirty_price=dur_conv_approx_dirty,
            )
        )

    return SensitivityProfileResult(
        bond_id=bond.bond_id,
        settlement_date=settlement_date,
        currency=bond.currency,
        base_yield=base_yield,
        base_dirty_price=p0_dirty,
        base_clean_price=p0_clean,
        base_accrued_interest=base_price.accrued_interest,
        modified_duration=mod_dur,
        convexity=conv,
        dv01=base_risk.dv01,
        points=tuple(points),
    )
