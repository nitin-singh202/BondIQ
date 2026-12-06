"""Deterministic parallel yield-shift scenario analysis service."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from bondiq.analytics.domain import (
    ScenarioAnalysisResult,
    ScenarioValuationItem,
    YieldShiftScenario,
    validate_finite_decimal,
)
from bondiq.analytics.exceptions import ScenarioValidationError
from bondiq.analytics.performance import get_cached_schedule_and_cash_flows
from bondiq.domain import BondDomainError, BondInstrument
from bondiq.pricing import calculate_risk_metrics, price_bond

_BPS_DIVISOR = Decimal("10000")
_HUNDRED = Decimal("100")
_HALF = Decimal("0.5")

DEFAULT_SCENARIO_SHIFTS_BPS: tuple[int, ...] = (-200, -100, -50, -25, 0, 25, 50, 100, 200)


def default_yield_shift_scenarios() -> tuple[YieldShiftScenario, ...]:
    """Return the standard Milestone 6 parallel yield-shift scenarios."""
    scenarios: list[YieldShiftScenario] = []
    for shift in DEFAULT_SCENARIO_SHIFTS_BPS:
        sign = "+" if shift > 0 else ""
        scenarios.append(
            YieldShiftScenario(
                scenario_id=f"shift_{sign}{shift}bps",
                shift_bps=Decimal(shift),
                label=f"{sign}{shift} bps",
            )
        )
    return tuple(scenarios)


def run_scenario_analysis(
    bond: BondInstrument,
    settlement_date: date,
    base_yield: Decimal,
    scenarios: Sequence[YieldShiftScenario] | None = None,
) -> ScenarioAnalysisResult:
    """Reprice a bond across deterministic parallel yield shifts using the M3 engine.

    Uses cached schedule and cash flows for the immutable bond and evaluates
    both exact M3 repriced values and duration/convexity approximations.
    """
    validate_finite_decimal(base_yield, "base_yield")

    resolved_scenarios: tuple[YieldShiftScenario, ...] = (
        default_yield_shift_scenarios() if scenarios is None else tuple(scenarios)
    )
    if not resolved_scenarios:
        raise ScenarioValidationError("scenarios must not be empty")

    seen_ids: set[str] = set()
    for sc in resolved_scenarios:
        if sc.scenario_id in seen_ids:
            raise ScenarioValidationError(f"Duplicate scenario_id: {sc.scenario_id}")
        seen_ids.add(sc.scenario_id)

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
        raise ScenarioValidationError(f"Base valuation failed: {exc}") from exc

    p0_dirty = base_price.dirty_price
    p0_clean = base_price.clean_price
    mod_dur = base_risk.modified_duration
    conv = base_risk.convexity

    items: list[ScenarioValuationItem] = []
    for sc in resolved_scenarios:
        dy = sc.shift_bps / _BPS_DIVISOR
        scenario_yield = base_yield + dy
        try:
            repriced = price_bond(
                bond,
                settlement_date,
                scenario_yield,
                schedule=schedule,
                cash_flows=cash_flows,
            )
        except BondDomainError as exc:
            raise ScenarioValidationError(
                f"Scenario '{sc.scenario_id}' (yield={scenario_yield}) is invalid: {exc}"
            ) from exc

        dirty_change = repriced.dirty_price - p0_dirty
        clean_change = repriced.clean_price - p0_clean
        dirty_pct = (dirty_change / p0_dirty) * _HUNDRED if p0_dirty != 0 else Decimal("0")
        clean_pct = (clean_change / p0_clean) * _HUNDRED if p0_clean != 0 else Decimal("0")

        dur_approx_change = -mod_dur * p0_dirty * dy
        dur_conv_approx_change = (-mod_dur * dy + _HALF * conv * dy * dy) * p0_dirty

        items.append(
            ScenarioValuationItem(
                scenario_id=sc.scenario_id,
                shift_bps=sc.shift_bps,
                label=sc.label,
                base_yield=base_yield,
                scenario_yield=scenario_yield,
                dirty_price=repriced.dirty_price,
                clean_price=repriced.clean_price,
                accrued_interest=repriced.accrued_interest,
                dirty_price_change=dirty_change,
                clean_price_change=clean_change,
                dirty_price_pct_change=dirty_pct,
                clean_price_pct_change=clean_pct,
                duration_approx_dirty_change=dur_approx_change,
                duration_convexity_approx_dirty_change=dur_conv_approx_change,
                approximation_error_duration_only=dur_approx_change - dirty_change,
                approximation_error_duration_convexity=dur_conv_approx_change - dirty_change,
            )
        )

    return ScenarioAnalysisResult(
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
        scenarios=tuple(items),
    )
