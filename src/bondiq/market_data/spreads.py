"""Credit spread validation and basis-point conversion."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from bondiq.market_data.domain import CreditSpreadObservation, ReferenceYieldCurve
from bondiq.market_data.enums import DataQualityStatus, SpreadType
from bondiq.market_data.exceptions import MarketDataValidationError

BPS_TO_DECIMAL = Decimal("0.0001")


def bps_to_decimal(spread_bps: Decimal) -> Decimal:
    """Convert basis points (1 bp = 0.0001) to decimal yield."""
    if (
        isinstance(spread_bps, bool)
        or not isinstance(spread_bps, Decimal)
        or not spread_bps.is_finite()
    ):
        raise MarketDataValidationError(f"spread_bps must be a finite Decimal, got {spread_bps!r}")
    if spread_bps < Decimal("-5000") or spread_bps > Decimal("50000"):
        raise MarketDataValidationError(
            f"spread_bps ({spread_bps}) is outside valid bounds [-5000, 50000]"
        )
    return spread_bps * BPS_TO_DECIMAL


def create_credit_spread_observation(
    *,
    issuer_or_bond_id: str,
    reference_curve: ReferenceYieldCurve,
    observation_date: datetime | object,
    spread_bps: Decimal,
    spread_type: SpreadType,
    currency: str,
    source_id: UUID | str,
    data_timestamp: datetime,
    quality_status: DataQualityStatus = DataQualityStatus.VALID,
    spread_id: UUID | None = None,
) -> CreditSpreadObservation:
    """Create a validated CreditSpreadObservation consistent with its reference curve."""
    norm_currency = currency.strip().upper()
    if norm_currency != reference_curve.currency:
        raise MarketDataValidationError(
            f"Spread currency ({norm_currency}) does not match "
            f"reference curve ({reference_curve.currency})"
        )
    spread_dec = bps_to_decimal(spread_bps)
    return CreditSpreadObservation(
        spread_id=spread_id or uuid4(),
        issuer_or_bond_id=issuer_or_bond_id,
        reference_curve_id=reference_curve.curve_id,
        observation_date=observation_date,  # type: ignore[arg-type]
        spread_bps=spread_bps,
        spread_decimal=spread_dec,
        spread_type=spread_type,
        currency=norm_currency,
        source_id=source_id,
        data_timestamp=data_timestamp,
        quality_status=quality_status,
    )
