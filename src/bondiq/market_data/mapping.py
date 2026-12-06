"""Bond-to-reference-curve mapping and thin pricing integration."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID

from bondiq.domain import BondInstrument
from bondiq.market_data.domain import (
    BondCurveMappingResult,
    CreditSpreadObservation,
    MarketReferenceYieldResult,
    ReferenceYieldCurve,
)
from bondiq.market_data.enums import CurveType, DataQualityStatus, InterpolationMethod
from bondiq.market_data.exceptions import CurveMappingError
from bondiq.market_data.interpolation import interpolate_yield


def map_bond_to_curve(
    bond: BondInstrument,
    curves: Sequence[ReferenceYieldCurve],
    *,
    valuation_date: date,
    market: str | None = None,
    preferred_curve_type: CurveType = CurveType.TREASURY_REFERENCE,
    allow_stale: bool = False,
) -> BondCurveMappingResult:
    """Select an appropriate reference curve for a bond with transparent provenance."""
    currency_matches = [c for c in curves if c.currency == bond.currency]
    if not currency_matches:
        raise CurveMappingError(
            f"No reference yield curve found for currency '{bond.currency}'"
        )

    type_matches = [c for c in currency_matches if c.curve_type == preferred_curve_type]
    if not type_matches:
        raise CurveMappingError(
            f"No {preferred_curve_type.value} curve found for currency '{bond.currency}'"
        )

    if market is not None:
        norm_market = market.strip().upper()
        type_matches = [c for c in type_matches if c.market == norm_market]
        if not type_matches:
            raise CurveMappingError(
                f"No {preferred_curve_type.value} curve found for {bond.currency}/{norm_market}"
            )

    eligible = [c for c in type_matches if c.valuation_date <= valuation_date]
    if not eligible:
        raise CurveMappingError(
            f"No curve available on or before valuation_date {valuation_date}"
        )

    exact_date = [c for c in eligible if c.valuation_date == valuation_date]
    if exact_date:
        selected = max(exact_date, key=lambda c: c.curve_version)
        reason = (
            f"Matched currency={bond.currency}, type={preferred_curve_type.value}, "
            f"exact valuation_date={valuation_date}, version={selected.curve_version}"
        )
    elif allow_stale:
        selected = max(eligible, key=lambda c: (c.valuation_date, c.curve_version))
        reason = (
            f"Matched currency={bond.currency}, type={preferred_curve_type.value}, "
            f"latest prior curve valuation_date={selected.valuation_date} (allow_stale=True)"
        )
    else:
        raise CurveMappingError(
            f"No non-stale curve for valuation_date {valuation_date} (allow_stale=False)"
        )

    return BondCurveMappingResult(
        bond_id=bond.bond_id,
        curve_id=selected.curve_id,
        curve_name=selected.curve_name,
        curve_version=selected.curve_version,
        currency=selected.currency,
        market=selected.market,
        curve_type=selected.curve_type,
        valuation_date=selected.valuation_date,
        selection_reason=reason,
    )


def resolve_market_reference_yield(
    bond: BondInstrument,
    valuation_date: date,
    curves: Sequence[ReferenceYieldCurve],
    *,
    market: str | None = None,
    preferred_curve_type: CurveType = CurveType.TREASURY_REFERENCE,
    interpolation_method: InterpolationMethod = InterpolationMethod.LINEAR,
    allow_extrapolation: bool = False,
    allow_stale: bool = False,
    spread: CreditSpreadObservation | None = None,
    snapshot_id: UUID | str | None = None,
) -> MarketReferenceYieldResult:
    """Resolve an explicit market reference yield (+ optional spread) for a bond."""
    if valuation_date >= bond.maturity_date:
        raise CurveMappingError(
            f"valuation_date ({valuation_date}) must precede bond maturity_date "
            f"({bond.maturity_date})"
        )

    mapping = map_bond_to_curve(
        bond,
        curves,
        valuation_date=valuation_date,
        market=market,
        preferred_curve_type=preferred_curve_type,
        allow_stale=allow_stale,
    )
    selected_curve = next(c for c in curves if c.curve_id == mapping.curve_id)

    tenor_years = Decimal((bond.maturity_date - valuation_date).days) / Decimal("365")
    ref_yield = interpolate_yield(
        selected_curve,
        tenor_years,
        method=interpolation_method,
        allow_extrapolation=allow_extrapolation,
    )

    spread_bps: Decimal | None = None
    spread_dec: Decimal | None = None
    spread_type = None
    all_in = ref_yield

    if spread is not None:
        if spread.quality_status != DataQualityStatus.VALID:
            raise CurveMappingError(
                f"Cannot apply spread with non-VALID status: {spread.quality_status.value}"
            )
        if spread.currency != bond.currency:
            raise CurveMappingError(
                f"Spread currency ({spread.currency}) does not match bond ({bond.currency})"
            )
        if spread.reference_curve_id != selected_curve.curve_id:
            raise CurveMappingError(
                "Spread reference_curve_id does not match mapped reference curve"
            )
        spread_bps = spread.spread_bps
        spread_dec = spread.spread_decimal
        spread_type = spread.spread_type
        all_in = ref_yield + spread_dec

    return MarketReferenceYieldResult(
        bond_id=bond.bond_id,
        valuation_date=valuation_date,
        curve_id=selected_curve.curve_id,
        curve_version=selected_curve.curve_version,
        yield_semantics=selected_curve.yield_semantics,
        maturity_tenor_years=tenor_years.quantize(Decimal("0.0001")),
        reference_yield_decimal=ref_yield,
        spread_bps=spread_bps,
        spread_decimal=spread_dec,
        spread_type=spread_type,
        all_in_yield_decimal=all_in,
        currency=bond.currency,
        mapping_reason=mapping.selection_reason,
        snapshot_id=snapshot_id,
    )
