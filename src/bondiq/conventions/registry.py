"""Central registry and dispatch for day-count conventions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from bondiq.conventions.actual_360 import year_fraction_act_360
from bondiq.conventions.actual_365_fixed import year_fraction_act_365_fixed
from bondiq.conventions.actual_actual import (
    year_fraction_act_act_icma,
    year_fraction_act_act_isda,
)
from bondiq.conventions.base import DayCountContext
from bondiq.conventions.thirty_360 import (
    year_fraction_30_360_us,
    year_fraction_30e_360,
    year_fraction_30e_360_isda,
)
from bondiq.domain.enums import DayCountConvention
from bondiq.domain.exceptions import UnsupportedConventionError
from bondiq.domain.schedule import ReferencePeriod

DayCountCalculator = Callable[[date, date, DayCountContext | None], Decimal]


@dataclass(frozen=True, slots=True)
class ConventionSpec:
    """Metadata and implementation binding for a day-count convention."""

    convention: DayCountConvention
    name: str
    calculator: DayCountCalculator
    requires_reference_periods: bool
    requires_maturity_date_on_feb_end: bool
    documentation: str


CONVENTION_REGISTRY: dict[DayCountConvention, ConventionSpec] = {
    DayCountConvention.ACT_360: ConventionSpec(
        convention=DayCountConvention.ACT_360,
        name="Actual/360",
        calculator=year_fraction_act_360,
        requires_reference_periods=False,
        requires_maturity_date_on_feb_end=False,
        documentation="Actual calendar days divided by 360.",
    ),
    DayCountConvention.ACT_365_FIXED: ConventionSpec(
        convention=DayCountConvention.ACT_365_FIXED,
        name="Actual/365 (Fixed)",
        calculator=year_fraction_act_365_fixed,
        requires_reference_periods=False,
        requires_maturity_date_on_feb_end=False,
        documentation="Actual calendar days divided by 365 regardless of leap years.",
    ),
    DayCountConvention.ACT_ACT_ISDA: ConventionSpec(
        convention=DayCountConvention.ACT_ACT_ISDA,
        name="Actual/Actual (ISDA)",
        calculator=year_fraction_act_act_isda,
        requires_reference_periods=False,
        requires_maturity_date_on_feb_end=False,
        documentation="Splits interval by calendar year using 365 or 366 days per year.",
    ),
    DayCountConvention.ACT_ACT_ICMA: ConventionSpec(
        convention=DayCountConvention.ACT_ACT_ICMA,
        name="Actual/Actual (ICMA)",
        calculator=year_fraction_act_act_icma,
        requires_reference_periods=True,
        requires_maturity_date_on_feb_end=False,
        documentation="ActualDays / (RefPeriodDays * PaymentsPerYear) using reference periods.",
    ),
    DayCountConvention.THIRTY_360_US: ConventionSpec(
        convention=DayCountConvention.THIRTY_360_US,
        name="30/360 (US / NASD)",
        calculator=year_fraction_30_360_us,
        requires_reference_periods=False,
        requires_maturity_date_on_feb_end=False,
        documentation="US/NASD 30/360 with 31st-day and February month-end adjustments.",
    ),
    DayCountConvention.THIRTY_E_360: ConventionSpec(
        convention=DayCountConvention.THIRTY_E_360,
        name="30E/360 (Eurobond Basis)",
        calculator=year_fraction_30e_360,
        requires_reference_periods=False,
        requires_maturity_date_on_feb_end=False,
        documentation="European 30E/360 clamping day 31 to 30; February not adjusted.",
    ),
    DayCountConvention.THIRTY_E_360_ISDA: ConventionSpec(
        convention=DayCountConvention.THIRTY_E_360_ISDA,
        name="30E/360 (ISDA)",
        calculator=year_fraction_30e_360_isda,
        requires_reference_periods=False,
        requires_maturity_date_on_feb_end=True,
        documentation="30E/360 ISDA adjusting end-of-February except end_date == maturity_date.",
    ),
}


def get_convention_spec(convention: DayCountConvention) -> ConventionSpec:
    """Look up a convention specification from the central registry."""
    if not isinstance(convention, DayCountConvention) or convention not in CONVENTION_REGISTRY:
        raise UnsupportedConventionError(f"Unsupported day-count convention: {convention!r}")
    return CONVENTION_REGISTRY[convention]


def year_fraction(
    start_date: date,
    end_date: date,
    convention: DayCountConvention,
    reference_period: ReferencePeriod | Sequence[ReferencePeriod] | None = None,
    *,
    maturity_date: date | None = None,
) -> Decimal:
    """Calculate the exact year fraction between start_date and end_date."""
    spec = get_convention_spec(convention)

    ref_tuple: tuple[ReferencePeriod, ...] | None = None
    if reference_period is not None:
        if isinstance(reference_period, ReferencePeriod):
            ref_tuple = (reference_period,)
        else:
            ref_tuple = tuple(reference_period)

    context = DayCountContext(reference_periods=ref_tuple, maturity_date=maturity_date)
    return spec.calculator(start_date, end_date, context)
