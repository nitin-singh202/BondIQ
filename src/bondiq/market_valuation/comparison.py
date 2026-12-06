"""Market-aware theoretical vs observed market price comparison service."""

from decimal import Decimal

from bondiq.market_valuation.domain import (
    MarketAwareValuationResult,
    MarketPriceComparisonResult,
    ObservedPriceBasis,
)
from bondiq.market_valuation.exceptions import PriceComparisonError


def compare_market_valuation(
    valuation: MarketAwareValuationResult,
    *,
    observed_price: Decimal | None = None,
    observed_currency: str | None = None,
    price_basis: ObservedPriceBasis = ObservedPriceBasis.CLEAN,
) -> MarketPriceComparisonResult:
    """Compare theoretical clean/dirty price against an optional observed market price."""
    if observed_price is None:
        return MarketPriceComparisonResult(
            bond_id=valuation.bond_id,
            valuation_date=valuation.valuation_date,
            settlement_date=valuation.settlement_date,
            theoretical_price_basis=price_basis,
            observed_price_basis=None,
            theoretical_clean_price=valuation.clean_price,
            theoretical_dirty_price=valuation.dirty_price,
            observed_market_price=None,
            price_difference=None,
            percentage_difference=None,
            yield_used=valuation.pricing_yield,
            currency=valuation.currency,
            provenance=valuation.provenance,
            warnings=valuation.warnings,
        )

    if isinstance(observed_price, bool) or not isinstance(observed_price, Decimal):
        raise PriceComparisonError(
            f"observed_price must be a Decimal, got {type(observed_price).__name__}"
        )
    if not observed_price.is_finite() or observed_price <= Decimal("0"):
        raise PriceComparisonError(
            f"observed_price must be finite and > 0, got {observed_price}"
        )

    if observed_currency is not None:
        norm_curr = observed_currency.strip().upper()
        if norm_curr != valuation.currency:
            raise PriceComparisonError(
                f"Observed price currency '{norm_curr}' does not match "
                f"bond currency '{valuation.currency}'"
            )

    theoretical = (
        valuation.clean_price
        if price_basis == ObservedPriceBasis.CLEAN
        else valuation.dirty_price
    )
    diff = theoretical - observed_price
    pct_diff = ((diff / observed_price) * Decimal("100")).quantize(Decimal("0.0001"))

    return MarketPriceComparisonResult(
        bond_id=valuation.bond_id,
        valuation_date=valuation.valuation_date,
        settlement_date=valuation.settlement_date,
        theoretical_price_basis=price_basis,
        observed_price_basis=price_basis,
        theoretical_clean_price=valuation.clean_price,
        theoretical_dirty_price=valuation.dirty_price,
        observed_market_price=observed_price,
        price_difference=diff,
        percentage_difference=pct_diff,
        yield_used=valuation.pricing_yield,
        currency=valuation.currency,
        provenance=valuation.provenance,
        warnings=valuation.warnings,
    )
