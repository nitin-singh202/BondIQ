"""Reproducible market data unit normalization, quality validation, and ingestion."""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from bondiq.market_data.domain import MarketDataObservation, MarketDataSource
from bondiq.market_data.enums import DataQualityStatus, TenorUnit, ValueUnit
from bondiq.market_data.exceptions import DuplicateObservationError, MarketDataValidationError


def normalize_yield_to_decimal(value: Decimal, unit: ValueUnit) -> Decimal:
    """Convert an observed yield or spread value into decimal yield units."""
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise MarketDataValidationError(f"Observed value must be a finite Decimal, got {value!r}")
    if unit == ValueUnit.DECIMAL_YIELD:
        return value
    if unit == ValueUnit.PERCENT_YIELD:
        return value / Decimal("100")
    if unit == ValueUnit.BASIS_POINTS:
        return value / Decimal("10000")
    raise MarketDataValidationError(f"Unsupported ValueUnit: {unit!r}")


def tenor_to_years(tenor_value: Decimal, tenor_unit: TenorUnit) -> Decimal:
    """Convert an explicit tenor in YEARS or MONTHS into Decimal years."""
    if (
        isinstance(tenor_value, bool)
        or not isinstance(tenor_value, Decimal)
        or not tenor_value.is_finite()
        or tenor_value <= Decimal("0")
    ):
        raise MarketDataValidationError(f"Tenor must be finite and > 0, got {tenor_value!r}")
    if tenor_unit == TenorUnit.YEARS:
        return tenor_value
    if tenor_unit == TenorUnit.MONTHS:
        return tenor_value / Decimal("12")
    raise MarketDataValidationError(f"Unsupported TenorUnit: {tenor_unit!r}")


def evaluate_observation_quality(
    normalized_decimal: Decimal,
    observation_date: date,
    *,
    reference_date: date | None = None,
    max_stale_days: int = 3,
) -> DataQualityStatus:
    """Evaluate observation quality (VALID, INVALID, or STALE)."""
    if not normalized_decimal.is_finite():
        return DataQualityStatus.INVALID
    if normalized_decimal < Decimal("-0.50") or normalized_decimal > Decimal("1.00"):
        return DataQualityStatus.INVALID
    if reference_date is not None:
        if observation_date > reference_date:
            return DataQualityStatus.INVALID
        if (reference_date - observation_date).days > max_stale_days:
            return DataQualityStatus.STALE
    return DataQualityStatus.VALID


def prepare_observations_for_ingestion(
    source: MarketDataSource,
    raw_items: Sequence[dict[str, object]],
    *,
    existing_keys: set[tuple[str, str, date, date]] | None = None,
    reference_date: date | None = None,
    max_stale_days: int = 3,
    reject_duplicates: bool = True,
) -> list[MarketDataObservation]:
    """Validate, normalize, and deduplicate raw observations against a MarketDataSource."""
    seen_keys: set[tuple[str, str, date, date]] = set(existing_keys or ())
    ingestion_ts = datetime.now(tz=UTC)
    prepared: list[MarketDataObservation] = []

    for item in raw_items:
        instrument_id = str(item["instrument_id"]).strip()
        instrument_type = str(item["instrument_type"]).strip()
        obs_date = item["observation_date"]
        mat_date = item["maturity_date"]
        if not isinstance(obs_date, date) or not isinstance(mat_date, date):
            raise MarketDataValidationError("observation_date and maturity_date must be dates")

        tenor_val = item["tenor_value"]
        raw_tenor_unit = item["tenor_unit"]
        tenor_unit = (
            raw_tenor_unit
            if isinstance(raw_tenor_unit, TenorUnit)
            else TenorUnit(str(raw_tenor_unit))
        )
        if not isinstance(tenor_val, Decimal):
            tenor_val = Decimal(str(tenor_val))
        tenor_years = tenor_to_years(tenor_val, tenor_unit)

        obs_val = item["observed_value"]
        if not isinstance(obs_val, Decimal):
            obs_val = Decimal(str(obs_val))
        raw_unit = item["unit"]
        unit = raw_unit if isinstance(raw_unit, ValueUnit) else ValueUnit(str(raw_unit))
        normalized = normalize_yield_to_decimal(obs_val, unit)

        currency = str(item["currency"]).strip().upper()
        if currency != source.currency:
            raise MarketDataValidationError(
                f"Observation currency '{currency}' does not match source '{source.currency}'"
            )

        dedup_key = (source.dataset_version, instrument_id, obs_date, mat_date)
        if dedup_key in seen_keys:
            if reject_duplicates:
                raise DuplicateObservationError(
                    f"Duplicate observation for {instrument_id} on {obs_date} -> {mat_date}"
                )
            continue
        seen_keys.add(dedup_key)

        quality = evaluate_observation_quality(
            normalized,
            obs_date,
            reference_date=reference_date,
            max_stale_days=max_stale_days,
        )

        prepared.append(
            MarketDataObservation(
                observation_id=uuid4(),
                instrument_id=instrument_id,
                instrument_type=instrument_type,
                observation_date=obs_date,
                tenor_years=tenor_years,
                maturity_date=mat_date,
                observed_value=obs_val,
                normalized_decimal_value=normalized,
                currency=currency,
                unit=unit,
                source_id=source.source_id,
                data_timestamp=source.data_timestamp,
                ingestion_timestamp=ingestion_ts,
                quality_status=quality,
                dataset_version=source.dataset_version,
            )
        )

    return prepared
