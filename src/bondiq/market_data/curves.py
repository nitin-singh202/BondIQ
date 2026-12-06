"""Deterministic reference yield curve construction."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from bondiq.domain.enums import DayCountConvention
from bondiq.market_data.domain import (
    MarketDataObservation,
    MarketDataSource,
    ReferenceYieldCurve,
    YieldCurveNode,
)
from bondiq.market_data.enums import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    YieldSemantics,
)
from bondiq.market_data.exceptions import CurveConstructionError


def construct_yield_curve(
    *,
    curve_name: str,
    curve_version: int,
    currency: str,
    market: str,
    curve_type: CurveType,
    yield_semantics: YieldSemantics,
    valuation_date: date,
    source: MarketDataSource,
    observations: Sequence[MarketDataObservation],
    construction_method: CurveConstructionMethod,
    compounding_convention: CompoundingConvention,
    day_count_convention: DayCountConvention,
    curve_id: UUID | None = None,
) -> ReferenceYieldCurve:
    """Construct an immutable reference yield curve from validated observations."""
    if not curve_name or not curve_name.strip():
        raise CurveConstructionError("curve_name must not be empty")
    if curve_version < 1:
        raise CurveConstructionError("curve_version must be >= 1")
    if not observations:
        raise CurveConstructionError("Cannot construct yield curve from empty observations")

    norm_currency = currency.strip().upper()
    if source.currency != norm_currency:
        raise CurveConstructionError(
            f"Source currency ({source.currency}) does not match curve currency ({norm_currency})"
        )

    if (
        yield_semantics == YieldSemantics.PAR_YIELD
        and construction_method == CurveConstructionMethod.DIRECT_ZERO_NODES
    ):
        raise CurveConstructionError(
            "DIRECT_ZERO_NODES construction cannot be labeled as PAR_YIELD"
        )
    if (
        yield_semantics in (YieldSemantics.ZERO_RATE, YieldSemantics.SPOT_RATE)
        and construction_method == CurveConstructionMethod.DIRECT_PAR_NODES
    ):
        raise CurveConstructionError(
            "DIRECT_PAR_NODES construction cannot be labeled as ZERO_RATE or SPOT_RATE "
            "without explicit bootstrapping"
        )

    seen_maturities: set[date] = set()
    seen_tenors = set()
    nodes: list[YieldCurveNode] = []

    for obs in observations:
        if obs.quality_status != DataQualityStatus.VALID:
            raise CurveConstructionError(
                f"Observation {obs.observation_id} has non-VALID status: {obs.quality_status.value}"
            )
        if obs.currency != norm_currency:
            raise CurveConstructionError(
                f"Observation {obs.observation_id} currency ({obs.currency}) "
                f"does not match curve ({norm_currency})"
            )
        if obs.observation_date != valuation_date:
            raise CurveConstructionError(
                f"Observation {obs.observation_id} date ({obs.observation_date}) "
                f"does not match valuation_date ({valuation_date})"
            )
        if obs.maturity_date in seen_maturities or obs.tenor_years in seen_tenors:
            raise CurveConstructionError(
                f"Duplicate maturity/tenor detected at {obs.maturity_date} ({obs.tenor_years}Y)"
            )
        seen_maturities.add(obs.maturity_date)
        seen_tenors.add(obs.tenor_years)

        nodes.append(
            YieldCurveNode(
                tenor_years=obs.tenor_years,
                maturity_date=obs.maturity_date,
                yield_decimal=obs.normalized_decimal_value,
                observation_id=obs.observation_id,
                source_id=obs.source_id,
            )
        )

    nodes.sort(key=lambda n: n.maturity_date)
    for idx in range(1, len(nodes)):
        if nodes[idx].tenor_years <= nodes[idx - 1].tenor_years:
            raise CurveConstructionError(
                "Tenor years must be strictly increasing with maturity_date"
            )

    return ReferenceYieldCurve(
        curve_id=curve_id or uuid4(),
        curve_name=curve_name.strip(),
        curve_version=curve_version,
        currency=norm_currency,
        market=market.strip().upper(),
        curve_type=curve_type,
        yield_semantics=yield_semantics,
        valuation_date=valuation_date,
        source_id=source.source_id,
        construction_method=construction_method,
        compounding_convention=compounding_convention,
        day_count_convention=day_count_convention,
        nodes=tuple(nodes),
        created_at=datetime.now(tz=UTC),
    )
