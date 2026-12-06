"""Unit tests for value_bond_from_market and M3 pricing engine integration."""

from datetime import date

from tests.unit.test_market_valuation_resolver import _setup_curve_and_bond

from bondiq.market_valuation import MarketValuationRequest, value_bond_from_market
from bondiq.pricing import calculate_bond_analytics


def test_value_bond_from_market_matches_m3_engine_exactly() -> None:
    _, curve, bond = _setup_curve_and_bond()
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
    )
    val = value_bond_from_market(bond, req, [curve])
    direct_m3 = calculate_bond_analytics(bond, date(2024, 4, 15), val.pricing_yield)

    assert val.dirty_price == direct_m3.price.dirty_price
    assert val.clean_price == direct_m3.price.clean_price
    assert val.accrued_interest == direct_m3.price.accrued_interest
    assert val.macaulay_duration == direct_m3.risk.macaulay_duration
    assert val.modified_duration == direct_m3.risk.modified_duration
    assert val.convexity == direct_m3.risk.convexity
    assert val.dv01 == direct_m3.risk.dv01
    assert val.dirty_price == val.clean_price + val.accrued_interest
