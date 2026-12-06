"""Independent reference validation against QuantLib 1.44."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
import QuantLib as ql

from bondiq.conventions import year_fraction
from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ReferencePeriod,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.schedule import generate_coupon_schedule


def _ql_date(d: date) -> ql.Date:
    return ql.Date(d.day, d.month, d.year)


@pytest.mark.parametrize(
    "start_d,end_d",
    [
        (date(2023, 1, 15), date(2023, 7, 15)),
        (date(2024, 1, 31), date(2024, 7, 31)),
        (date(2024, 2, 29), date(2025, 2, 28)),
        (date(2024, 7, 1), date(2025, 7, 1)),
        (date(2023, 12, 15), date(2024, 3, 15)),
    ],
)
def test_day_count_matches_quantlib_reference(start_d: date, end_d: date) -> None:
    d1, d2 = _ql_date(start_d), _ql_date(end_d)

    cases = [
        (DayCountConvention.ACT_360, ql.Actual360()),
        (DayCountConvention.ACT_365_FIXED, ql.Actual365Fixed()),
        (DayCountConvention.ACT_ACT_ISDA, ql.ActualActual(ql.ActualActual.ISDA)),
        (DayCountConvention.THIRTY_360_US, ql.Thirty360(ql.Thirty360.USA)),
        (DayCountConvention.THIRTY_E_360, ql.Thirty360(ql.Thirty360.European)),
    ]

    for conv, ql_dc in cases:
        bondiq_yf = float(year_fraction(start_d, end_d, conv))
        ql_yf = ql_dc.yearFraction(d1, d2)
        assert bondiq_yf == pytest.approx(ql_yf, abs=1e-12), (
            f"Mismatch for {conv} on {start_d}->{end_d}"
        )


def test_act_act_icma_matches_quantlib_isma() -> None:
    d1, d2 = date(2024, 3, 15), date(2024, 7, 15)
    ref_start, ref_end = date(2024, 1, 15), date(2024, 7, 15)

    bondiq_yf = float(
        year_fraction(
            d1,
            d2,
            DayCountConvention.ACT_ACT_ICMA,
            reference_period=ReferencePeriod(ref_start, ref_end, CouponFrequency.SEMIANNUAL),
        )
    )
    ql_icma = ql.ActualActual(ql.ActualActual.ISMA)
    ql_yf = ql_icma.yearFraction(_ql_date(d1), _ql_date(d2), _ql_date(ref_start), _ql_date(ref_end))
    assert bondiq_yf == pytest.approx(ql_yf, abs=1e-12)


def test_regular_semiannual_schedule_matches_quantlib() -> None:
    issue = date(2024, 1, 15)
    maturity = date(2026, 1, 15)
    bond = BondInstrument(
        bond_id=uuid4(),
        name="QL Comparison Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=issue,
        maturity_date=maturity,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
    )
    schedule = generate_coupon_schedule(bond)
    bondiq_dates = [bond.issue_date] + [p.accrual_end for p in schedule.periods]

    ql_sched = ql.Schedule(
        _ql_date(issue),
        _ql_date(maturity),
        ql.Period(ql.Semiannual),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
    )
    ql_dates = [date(d.year(), d.month(), d.dayOfMonth()) for d in ql_sched]
    assert bondiq_dates == ql_dates


@pytest.mark.parametrize(
    "start_d,end_d,mat_d",
    [
        (date(2024, 1, 31), date(2024, 7, 31), date(2025, 1, 31)),
        (date(2024, 1, 31), date(2024, 7, 31), date(2024, 7, 31)),
        (date(2024, 2, 29), date(2024, 8, 31), date(2025, 2, 28)),
        (date(2023, 2, 28), date(2023, 8, 31), date(2024, 2, 29)),
        (date(2023, 8, 31), date(2024, 2, 29), date(2025, 2, 28)),
        (date(2023, 8, 31), date(2024, 2, 29), date(2024, 2, 29)),
        (date(2022, 8, 31), date(2023, 2, 28), date(2024, 2, 29)),
        (date(2022, 8, 31), date(2023, 2, 28), date(2023, 2, 28)),
    ],
)
def test_30e_360_isda_matches_quantlib(start_d: date, end_d: date, mat_d: date) -> None:
    bondiq_yf = float(
        year_fraction(start_d, end_d, DayCountConvention.THIRTY_E_360_ISDA, maturity_date=mat_d)
    )
    ql_dc = ql.Thirty360(ql.Thirty360.ISDA, _ql_date(mat_d))
    ql_yf = ql_dc.yearFraction(_ql_date(start_d), _ql_date(end_d))
    assert bondiq_yf == pytest.approx(ql_yf, abs=1e-12)


def test_act_act_icma_long_stubs_match_quantlib() -> None:
    ql_icma = ql.ActualActual(ql.ActualActual.ISMA)

    # Long First stub
    b_lf = BondInstrument(
        bond_id=uuid4(),
        name="QL Long First",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2023, 11, 15),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.LONG,
    )
    s_lf = generate_coupon_schedule(b_lf)
    ql_sched_lf = ql.Schedule(
        _ql_date(date(2023, 11, 15)),
        _ql_date(date(2025, 7, 15)),
        ql.Period(ql.Semiannual),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
        _ql_date(date(2024, 7, 15)),
    )
    ql_bond_lf = ql.FixedRateBond(0, 1000.0, ql_sched_lf, [0.05], ql_icma, ql.Unadjusted)
    ql_c_lf = [ql.as_coupon(cf) for cf in ql_bond_lf.cashflows() if ql.as_coupon(cf) is not None]
    for p, qc in zip(s_lf.periods, ql_c_lf, strict=True):
        bq = float(
            year_fraction(
                p.accrual_start,
                p.accrual_end,
                DayCountConvention.ACT_ACT_ICMA,
                reference_period=p.reference_periods,
            )
        )
        assert bq == pytest.approx(qc.accrualPeriod(), abs=1e-12)
