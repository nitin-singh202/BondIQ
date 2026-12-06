"""Independent reference validation of pricing and risk metrics against QuantLib 1.44."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
import QuantLib as ql

from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.pricing import (
    calculate_accrued_interest,
    calculate_convexity,
    calculate_duration,
    price_bond,
    solve_ytm,
)


def _qd(d: date) -> ql.Date:
    return ql.Date(d.day, d.month, d.year)


def _ql_freq(freq: CouponFrequency) -> int:
    return {
        CouponFrequency.ANNUAL: ql.Annual,
        CouponFrequency.SEMIANNUAL: ql.Semiannual,
        CouponFrequency.QUARTERLY: ql.Quarterly,
        CouponFrequency.MONTHLY: ql.Monthly,
    }[freq]


def _ql_dc(conv: DayCountConvention) -> ql.DayCounter:
    return {
        DayCountConvention.ACT_360: ql.Actual360(),
        DayCountConvention.ACT_365_FIXED: ql.Actual365Fixed(),
        DayCountConvention.ACT_ACT_ISDA: ql.ActualActual(ql.ActualActual.ISDA),
        DayCountConvention.ACT_ACT_ICMA: ql.ActualActual(ql.ActualActual.ISMA),
        DayCountConvention.THIRTY_360_US: ql.Thirty360(ql.Thirty360.USA),
        DayCountConvention.THIRTY_E_360: ql.Thirty360(ql.Thirty360.European),
    }[conv]


def _build_ql_bond(bond: BondInstrument) -> ql.FixedRateBond:
    ql_rule = (
        ql.DateGeneration.Backward
        if bond.schedule_generation_rule == ScheduleGenerationRule.BACKWARD
        else ql.DateGeneration.Forward
    )
    first_d = _qd(bond.first_coupon_date) if bond.first_coupon_date else ql.Date()
    next_last_d = _qd(bond.last_coupon_date) if bond.last_coupon_date else ql.Date()
    ql_sched = ql.Schedule(
        _qd(bond.issue_date),
        _qd(bond.maturity_date),
        ql.Period(_ql_freq(bond.coupon_frequency)),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql_rule,
        bond.end_of_month_rule,
        first_d,
        next_last_d,
    )
    return ql.FixedRateBond(
        0,
        float(bond.face_value),
        ql_sched,
        [float(bond.coupon_rate)],
        _ql_dc(bond.day_count_convention),
        ql.Unadjusted,
    )


@pytest.mark.parametrize(
    "freq,conv,issue,maturity,settle,coupon,yld",
    [
        (
            CouponFrequency.ANNUAL,
            DayCountConvention.ACT_ACT_ICMA,
            date(2024, 1, 15),
            date(2027, 1, 15),
            date(2024, 7, 15),
            "0.05",
            "0.05",
        ),
        (
            CouponFrequency.SEMIANNUAL,
            DayCountConvention.ACT_ACT_ICMA,
            date(2024, 1, 15),
            date(2026, 1, 15),
            date(2024, 4, 15),
            "0.05",
            "0.06",
        ),
        (
            CouponFrequency.QUARTERLY,
            DayCountConvention.ACT_360,
            date(2024, 1, 15),
            date(2026, 1, 15),
            date(2024, 2, 29),
            "0.04",
            "0.03",
        ),
        (
            CouponFrequency.MONTHLY,
            DayCountConvention.ACT_365_FIXED,
            date(2024, 1, 15),
            date(2025, 1, 15),
            date(2024, 3, 1),
            "0.06",
            "-0.01",
        ),
        (
            CouponFrequency.SEMIANNUAL,
            DayCountConvention.THIRTY_360_US,
            date(2024, 1, 15),
            date(2026, 1, 15),
            date(2024, 7, 15),
            "0.00",
            "0.045",
        ),
        (
            CouponFrequency.SEMIANNUAL,
            DayCountConvention.THIRTY_E_360,
            date(2024, 1, 15),
            date(2026, 1, 15),
            date(2024, 4, 15),
            "0.05",
            "0.05",
        ),
    ],
)
def test_pricing_and_risk_matches_quantlib_regular_bonds(
    freq: CouponFrequency,
    conv: DayCountConvention,
    issue: date,
    maturity: date,
    settle: date,
    coupon: str,
    yld: str,
) -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="QL Reference Bond",
        currency="USD",
        face_value=Decimal("100.00"),
        coupon_rate=Decimal(coupon),
        coupon_frequency=freq,
        issue_date=issue,
        maturity_date=maturity,
        day_count_convention=conv,
    )
    ql_bond = _build_ql_bond(bond)
    ql_dc = _ql_dc(conv)
    ql_f = _ql_freq(freq)
    ql_settle = _qd(settle)
    y_f = float(yld)
    ql_rate = ql.InterestRate(y_f, ql_dc, ql.Compounded, ql_f)

    # Accrued interest
    bq_accrued = float(calculate_accrued_interest(bond, settle).unrounded_accrued_interest)
    ql_accrued = ql_bond.accruedAmount(ql_settle)
    assert bq_accrued == pytest.approx(ql_accrued, abs=1e-6)

    # Dirty and Clean price (face 100 -> QuantLib dirtyPrice/cleanPrice are per 100 face)
    bq_price = price_bond(bond, settle, Decimal(yld))
    ql_dirty = ql_bond.dirtyPrice(y_f, ql_dc, ql.Compounded, ql_f, ql_settle)
    ql_clean = ql_bond.cleanPrice(y_f, ql_dc, ql.Compounded, ql_f, ql_settle)
    assert float(bq_price.unrounded_dirty_price) == pytest.approx(ql_dirty, abs=1e-4)
    assert float(bq_price.unrounded_clean_price) == pytest.approx(ql_clean, abs=1e-4)

    # YTM
    bq_ytm = solve_ytm(bond, settle, dirty_price=bq_price.unrounded_dirty_price)
    ql_ytm = ql_bond.bondYield(
        ql.BondPrice(ql_clean, ql.BondPrice.Clean),
        ql_dc,
        ql.Compounded,
        ql_f,
        ql_settle,
        1e-10,
        100,
        0.05,
    )
    assert float(bq_ytm.annual_ytm) == pytest.approx(ql_ytm, abs=1e-6)

    # Duration & Convexity
    bq_mac, bq_mod = calculate_duration(bond, settle, Decimal(yld))
    ql_mac = ql.BondFunctions.duration(
        ql_bond, ql_rate, ql.Duration.Macaulay, ql_settle
    )
    ql_mod = ql.BondFunctions.duration(
        ql_bond, ql_rate, ql.Duration.Modified, ql_settle
    )
    assert float(bq_mac) == pytest.approx(ql_mac, abs=1e-4)
    assert float(bq_mod) == pytest.approx(ql_mod, abs=1e-4)

    bq_conv = calculate_convexity(bond, settle, Decimal(yld))
    ql_conv = ql.BondFunctions.convexity(ql_bond, ql_rate, ql_settle)
    assert float(bq_conv) == pytest.approx(ql_conv, abs=1e-3)


def test_pricing_matches_quantlib_for_short_and_long_stubs() -> None:
    # Short first stub (2024-03-15 -> 2025-07-15)
    short_first = BondInstrument(
        bond_id=uuid4(),
        name="QL Short First",
        currency="USD",
        face_value=Decimal("100.00"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 3, 15),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.SHORT,
    )
    ql_sf = _build_ql_bond(short_first)
    settle = date(2024, 5, 15)
    ql_dc_icma = ql.ActualActual(ql.ActualActual.ISMA)
    bq_p = price_bond(short_first, settle, Decimal("0.06"))
    assert float(bq_p.unrounded_dirty_price) == pytest.approx(
        ql_sf.dirtyPrice(0.06, ql_dc_icma, ql.Compounded, ql.Semiannual, _qd(settle)), abs=1e-4
    )
    assert float(bq_p.unrounded_clean_price) == pytest.approx(
        ql_sf.cleanPrice(0.06, ql_dc_icma, ql.Compounded, ql.Semiannual, _qd(settle)), abs=1e-4
    )


@pytest.mark.parametrize(
    "name,iss,mat,settle,rule,stub_policy,first_d,next_last_d",
    [
        (
            "Long First",
            date(2023, 11, 15),
            date(2025, 7, 15),
            date(2024, 5, 15),
            ScheduleGenerationRule.BACKWARD,
            StubPolicy.LONG,
            date(2024, 7, 15),
            None,
        ),
        (
            "Short Final",
            date(2024, 1, 15),
            date(2025, 4, 15),
            date(2024, 10, 15),
            ScheduleGenerationRule.FORWARD,
            StubPolicy.SHORT,
            None,
            None,
        ),
        (
            "Long Final",
            date(2024, 1, 15),
            date(2025, 4, 15),
            date(2024, 10, 15),
            ScheduleGenerationRule.FORWARD,
            StubPolicy.LONG,
            None,
            date(2024, 7, 15),
        ),
        (
            "Leap-year mid",
            date(2024, 1, 15),
            date(2026, 1, 15),
            date(2024, 2, 29),
            ScheduleGenerationRule.BACKWARD,
            StubPolicy.SHORT,
            None,
            None,
        ),
    ],
)
def test_pricing_and_risk_matches_quantlib_stubs_and_leap_year(
    name: str,
    iss: date,
    mat: date,
    settle: date,
    rule: ScheduleGenerationRule,
    stub_policy: StubPolicy,
    first_d: date | None,
    next_last_d: date | None,
) -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name=name,
        currency="USD",
        face_value=Decimal("100.00"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=iss,
        maturity_date=mat,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=rule,
        stub_policy=stub_policy,
    )
    ql_rule = (
        ql.DateGeneration.Backward
        if rule == ScheduleGenerationRule.BACKWARD
        else ql.DateGeneration.Forward
    )
    ql_dc = ql.ActualActual(ql.ActualActual.ISMA)
    ql_sched = ql.Schedule(
        _qd(iss),
        _qd(mat),
        ql.Period(ql.Semiannual),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql_rule,
        False,
        _qd(first_d) if first_d else ql.Date(),
        _qd(next_last_d) if next_last_d else ql.Date(),
    )
    ql_bond = ql.FixedRateBond(0, 100.0, ql_sched, [0.05], ql_dc, ql.Unadjusted)
    ql_rate = ql.InterestRate(0.06, ql_dc, ql.Compounded, ql.Semiannual)

    bq_p = price_bond(bond, settle, Decimal("0.06"))
    assert float(bq_p.unrounded_dirty_price) == pytest.approx(
        ql_bond.dirtyPrice(0.06, ql_dc, ql.Compounded, ql.Semiannual, _qd(settle)), abs=1e-10
    )
    assert float(bq_p.unrounded_clean_price) == pytest.approx(
        ql_bond.cleanPrice(0.06, ql_dc, ql.Compounded, ql.Semiannual, _qd(settle)), abs=1e-10
    )

    bq_mac, bq_mod = calculate_duration(bond, settle, Decimal("0.06"))
    assert float(bq_mac) == pytest.approx(
        ql.BondFunctions.duration(ql_bond, ql_rate, ql.Duration.Macaulay, _qd(settle)), abs=1e-7
    )
    assert float(bq_mod) == pytest.approx(
        ql.BondFunctions.duration(ql_bond, ql_rate, ql.Duration.Modified, _qd(settle)), abs=1e-7
    )

    bq_conv = calculate_convexity(bond, settle, Decimal("0.06"))
    assert float(bq_conv) == pytest.approx(
        ql.BondFunctions.convexity(ql_bond, ql_rate, _qd(settle)), abs=1e-7
    )
