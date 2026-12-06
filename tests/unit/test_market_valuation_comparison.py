"""Unit tests for compare_market_valuation."""

from datetime import date
from decimal import Decimal

import pytest
from tests.unit.test_market_valuation_resolver import _setup_curve_and_bond

from bondiq.market_valuation import (
    MarketValuationRequest,
    ObservedPriceBasis,
    PriceComparisonError,
    compare_market_valuation,
    value_bond_from_market,
)


def test_compare_market_valuation_clean_dirty_and_missing_observed_price() -> None:
    _, curve, bond = _setup_curve_and_bond()
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
    )
    val = value_bond_from_market(bond, req, [curve])

    no_obs = compare_market_valuation(val)
    assert no_obs.observed_market_price is None
    assert no_obs.price_difference is None
    assert no_obs.percentage_difference is None

    obs_clean = Decimal("1000.00")
    cmp_clean = compare_market_valuation(
        val,
        observed_price=obs_clean,
        observed_currency="USD",
        price_basis=ObservedPriceBasis.CLEAN,
    )
    assert cmp_clean.price_difference == val.clean_price - obs_clean
    assert cmp_clean.percentage_difference == (
        ((val.clean_price - obs_clean) / obs_clean) * Decimal("100")
    ).quantize(Decimal("0.0001"))

    with pytest.raises(PriceComparisonError, match="finite and > 0"):
        compare_market_valuation(val, observed_price=Decimal("0"))
    with pytest.raises(PriceComparisonError, match="currency"):
        compare_market_valuation(val, observed_price=Decimal("1000"), observed_currency="EUR")
