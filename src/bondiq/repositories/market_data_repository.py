"""PostgreSQL repositories for market data sources, observations, curves, spreads, and snapshots."""

from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from bondiq.domain.enums import DayCountConvention
from bondiq.market_data.domain import (
    CreditSpreadObservation,
    MarketDataObservation,
    MarketDataSnapshot,
    MarketDataSource,
    ReferenceYieldCurve,
    YieldCurveNode,
)
from bondiq.market_data.enums import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    SourceType,
    SpreadType,
    ValueUnit,
    YieldSemantics,
)
from bondiq.market_data.exceptions import (
    CurveConstructionError,
    DuplicateObservationError,
    MarketDataValidationError,
    SnapshotError,
)
from bondiq.models.market_data import (
    CreditSpreadObservationRecord,
    MarketDataObservationRecord,
    MarketDataSnapshotRecord,
    MarketDataSourceRecord,
    SnapshotCurveLinkRecord,
    SnapshotObservationLinkRecord,
    YieldCurveNodeRecord,
    YieldCurveRecord,
)


class MarketDataRepository:
    """Data-access repository for Milestone 4 market data and curve persistence."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_or_create_source(self, source: MarketDataSource) -> MarketDataSource:
        """Idempotently persist or retrieve a MarketDataSource by (source_name, dataset_version)."""
        stmt = select(MarketDataSourceRecord).where(
            MarketDataSourceRecord.source_name == source.source_name,
            MarketDataSourceRecord.dataset_version == source.dataset_version,
        )
        existing = self._session.scalar(stmt)
        if existing is not None:
            return self._source_to_domain(existing)

        record = MarketDataSourceRecord(
            id=UUID(str(source.source_id)),
            source_name=source.source_name,
            source_type=source.source_type.value,
            provider=source.provider,
            source_url=source.source_url,
            retrieved_at=source.retrieved_at,
            data_timestamp=source.data_timestamp,
            currency=source.currency,
            market=source.market,
            dataset_version=source.dataset_version,
            description=source.description,
        )
        self._session.add(record)
        self._session.commit()
        self._session.refresh(record)
        return self._source_to_domain(record)

    def get_source(self, source_id: UUID) -> MarketDataSource | None:
        record = self._session.get(MarketDataSourceRecord, source_id)
        return self._source_to_domain(record) if record else None

    def list_sources(self) -> list[MarketDataSource]:
        stmt = select(MarketDataSourceRecord).order_by(MarketDataSourceRecord.created_at.desc())
        return [self._source_to_domain(r) for r in self._session.scalars(stmt).all()]

    def create_observations(
        self,
        observations: Sequence[MarketDataObservation],
        *,
        skip_duplicates: bool = False,
    ) -> list[MarketDataObservation]:
        """Persist observations; skip duplicates idempotently or raise DuplicateObservationError."""
        saved: list[MarketDataObservation] = []
        for obs in observations:
            src_id = UUID(str(obs.source_id))
            stmt = select(MarketDataObservationRecord).where(
                MarketDataObservationRecord.source_id == src_id,
                MarketDataObservationRecord.dataset_version == obs.dataset_version,
                MarketDataObservationRecord.instrument_id == obs.instrument_id,
                MarketDataObservationRecord.observation_date == obs.observation_date,
                MarketDataObservationRecord.maturity_date == obs.maturity_date,
            )
            existing = self._session.scalar(stmt)
            if existing is not None:
                if skip_duplicates:
                    saved.append(self._obs_to_domain(existing))
                    continue
                raise DuplicateObservationError(
                    f"Duplicate observation for {obs.instrument_id} on {obs.observation_date}"
                )

            rec = MarketDataObservationRecord(
                id=UUID(str(obs.observation_id)),
                source_id=src_id,
                dataset_version=obs.dataset_version,
                instrument_id=obs.instrument_id,
                instrument_type=obs.instrument_type,
                observation_date=obs.observation_date,
                tenor_years=obs.tenor_years,
                maturity_date=obs.maturity_date,
                observed_value=obs.observed_value,
                normalized_decimal_value=obs.normalized_decimal_value,
                currency=obs.currency,
                unit=obs.unit.value,
                data_timestamp=obs.data_timestamp,
                ingestion_timestamp=obs.ingestion_timestamp,
                quality_status=obs.quality_status.value,
            )
            self._session.add(rec)
            try:
                self._session.commit()
            except IntegrityError as exc:
                self._session.rollback()
                raise DuplicateObservationError("Duplicate observation rejected") from exc
            self._session.refresh(rec)
            saved.append(self._obs_to_domain(rec))
        return saved

    def list_observations(
        self,
        *,
        currency: str | None = None,
        observation_date: date | None = None,
        quality_status: DataQualityStatus | None = None,
    ) -> list[MarketDataObservation]:
        stmt = select(MarketDataObservationRecord)
        if currency is not None:
            stmt = stmt.where(MarketDataObservationRecord.currency == currency.upper())
        if observation_date is not None:
            stmt = stmt.where(MarketDataObservationRecord.observation_date == observation_date)
        if quality_status is not None:
            stmt = stmt.where(MarketDataObservationRecord.quality_status == quality_status.value)
        stmt = stmt.order_by(
            MarketDataObservationRecord.observation_date.desc(),
            MarketDataObservationRecord.tenor_years.asc(),
        )
        return [self._obs_to_domain(r) for r in self._session.scalars(stmt).all()]

    def get_observations_by_ids(
        self, observation_ids: Sequence[UUID]
    ) -> list[MarketDataObservation]:
        if not observation_ids:
            return []
        stmt = select(MarketDataObservationRecord).where(
            MarketDataObservationRecord.id.in_(observation_ids)
        )
        return [self._obs_to_domain(r) for r in self._session.scalars(stmt).all()]

    def save_curve(self, curve: ReferenceYieldCurve) -> ReferenceYieldCurve:
        """Persist an immutable ReferenceYieldCurve and its nodes."""
        rec = YieldCurveRecord(
            id=UUID(str(curve.curve_id)),
            curve_name=curve.curve_name,
            curve_version=curve.curve_version,
            currency=curve.currency,
            market=curve.market,
            curve_type=curve.curve_type.value,
            yield_semantics=curve.yield_semantics.value,
            valuation_date=curve.valuation_date,
            source_id=UUID(str(curve.source_id)),
            construction_method=curve.construction_method.value,
            compounding_convention=curve.compounding_convention.value,
            day_count_convention=curve.day_count_convention.value,
            nodes=[
                YieldCurveNodeRecord(
                    observation_id=UUID(str(n.observation_id)),
                    source_id=UUID(str(n.source_id)),
                    tenor_years=n.tenor_years,
                    maturity_date=n.maturity_date,
                    yield_decimal=n.yield_decimal,
                )
                for n in curve.nodes
            ],
        )
        self._session.add(rec)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise CurveConstructionError(
                f"Curve '{curve.curve_name}' v{curve.curve_version} for {curve.valuation_date} "
                f"already exists"
            ) from exc
        return self.get_curve(rec.id)  # type: ignore[return-value]

    def get_curve(self, curve_id: UUID) -> ReferenceYieldCurve | None:
        stmt = (
            select(YieldCurveRecord)
            .options(selectinload(YieldCurveRecord.nodes))
            .where(YieldCurveRecord.id == curve_id)
        )
        rec = self._session.scalar(stmt)
        return self._curve_to_domain(rec) if rec else None

    def list_curves(
        self,
        *,
        currency: str | None = None,
        valuation_date: date | None = None,
    ) -> list[ReferenceYieldCurve]:
        stmt = select(YieldCurveRecord).options(selectinload(YieldCurveRecord.nodes))
        if currency is not None:
            stmt = stmt.where(YieldCurveRecord.currency == currency.upper())
        if valuation_date is not None:
            stmt = stmt.where(YieldCurveRecord.valuation_date == valuation_date)
        stmt = stmt.order_by(
            YieldCurveRecord.valuation_date.desc(), YieldCurveRecord.curve_version.desc()
        )
        return [self._curve_to_domain(r) for r in self._session.scalars(stmt).all()]

    def create_credit_spread(self, spread: CreditSpreadObservation) -> CreditSpreadObservation:
        rec = CreditSpreadObservationRecord(
            id=UUID(str(spread.spread_id)),
            issuer_or_bond_id=spread.issuer_or_bond_id,
            reference_curve_id=UUID(str(spread.reference_curve_id)),
            observation_date=spread.observation_date,
            spread_bps=spread.spread_bps,
            spread_decimal=spread.spread_decimal,
            spread_type=spread.spread_type.value,
            currency=spread.currency,
            source_id=UUID(str(spread.source_id)),
            data_timestamp=spread.data_timestamp,
            quality_status=spread.quality_status.value,
        )
        self._session.add(rec)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise MarketDataValidationError("Invalid credit spread foreign key reference") from exc
        self._session.refresh(rec)
        return self._spread_to_domain(rec)

    def list_credit_spreads(
        self,
        *,
        issuer_or_bond_id: str | None = None,
        reference_curve_id: UUID | None = None,
    ) -> list[CreditSpreadObservation]:
        stmt = select(CreditSpreadObservationRecord)
        if issuer_or_bond_id is not None:
            stmt = stmt.where(CreditSpreadObservationRecord.issuer_or_bond_id == issuer_or_bond_id)
        if reference_curve_id is not None:
            stmt = stmt.where(
                CreditSpreadObservationRecord.reference_curve_id == reference_curve_id
            )
        stmt = stmt.order_by(CreditSpreadObservationRecord.observation_date.desc())
        return [self._spread_to_domain(r) for r in self._session.scalars(stmt).all()]

    def get_credit_spread(self, spread_id: UUID) -> CreditSpreadObservation | None:
        """Retrieve a CreditSpreadObservation by its UUID, or None if not found."""
        rec = self._session.get(CreditSpreadObservationRecord, spread_id)
        return self._spread_to_domain(rec) if rec else None

    def create_snapshot(
        self,
        *,
        snapshot_id: UUID,
        valuation_date: date,
        curve_ids: Sequence[UUID],
        observation_ids: Sequence[UUID],
    ) -> MarketDataSnapshot:
        """Create an immutable snapshot linking exact curves and observations."""
        if not curve_ids and not observation_ids:
            raise SnapshotError("Snapshot must reference at least one curve or observation")

        obs_records = self.get_observations_by_ids(list(observation_ids))
        if len(obs_records) != len(set(observation_ids)):
            raise SnapshotError("One or more observation_ids do not exist")

        quality_summary: dict[str, int] = {}
        for obs in obs_records:
            key = obs.quality_status.value
            quality_summary[key] = quality_summary.get(key, 0) + 1

        snap_rec = MarketDataSnapshotRecord(
            id=snapshot_id,
            valuation_date=valuation_date,
            quality_summary=quality_summary,
        )
        self._session.add(snap_rec)
        self._session.flush()

        for cid in dict.fromkeys(curve_ids):
            self._session.add(SnapshotCurveLinkRecord(snapshot_id=snapshot_id, curve_id=cid))
        for oid in dict.fromkeys(observation_ids):
            self._session.add(
                SnapshotObservationLinkRecord(snapshot_id=snapshot_id, observation_id=oid)
            )

        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise SnapshotError("Snapshot references invalid curve_id or observation_id") from exc

        return self.get_snapshot(snapshot_id)  # type: ignore[return-value]

    def get_snapshot(self, snapshot_id: UUID) -> MarketDataSnapshot | None:
        snap_rec = self._session.get(MarketDataSnapshotRecord, snapshot_id)
        if snap_rec is None:
            return None

        curve_ids = tuple(
            self._session.scalars(
                select(SnapshotCurveLinkRecord.curve_id).where(
                    SnapshotCurveLinkRecord.snapshot_id == snapshot_id
                )
            ).all()
        )
        obs_ids = tuple(
            self._session.scalars(
                select(SnapshotObservationLinkRecord.observation_id).where(
                    SnapshotObservationLinkRecord.snapshot_id == snapshot_id
                )
            ).all()
        )
        obs_list = self.get_observations_by_ids(list(obs_ids))
        source_ids = tuple(
            dict.fromkeys(UUID(str(o.source_id)) for o in obs_list)
        )
        dataset_versions = tuple(dict.fromkeys(o.dataset_version for o in obs_list))

        return MarketDataSnapshot(
            snapshot_id=snap_rec.id,
            valuation_date=snap_rec.valuation_date,
            source_ids=source_ids,
            dataset_versions=dataset_versions,
            curve_ids=curve_ids,
            observation_ids=obs_ids,
            quality_summary=snap_rec.quality_summary,
            created_at=snap_rec.created_at,
        )

    @staticmethod
    def _source_to_domain(rec: MarketDataSourceRecord) -> MarketDataSource:
        return MarketDataSource(
            source_id=rec.id,
            source_name=rec.source_name,
            source_type=SourceType(rec.source_type),
            provider=rec.provider,
            source_url=rec.source_url,
            retrieved_at=rec.retrieved_at,
            data_timestamp=rec.data_timestamp,
            currency=rec.currency,
            market=rec.market,
            dataset_version=rec.dataset_version,
            description=rec.description,
        )

    @staticmethod
    def _obs_to_domain(rec: MarketDataObservationRecord) -> MarketDataObservation:
        return MarketDataObservation(
            observation_id=rec.id,
            instrument_id=rec.instrument_id,
            instrument_type=rec.instrument_type,
            observation_date=rec.observation_date,
            tenor_years=rec.tenor_years,
            maturity_date=rec.maturity_date,
            observed_value=rec.observed_value,
            normalized_decimal_value=rec.normalized_decimal_value,
            currency=rec.currency,
            unit=ValueUnit(rec.unit),
            source_id=rec.source_id,
            data_timestamp=rec.data_timestamp,
            ingestion_timestamp=rec.ingestion_timestamp,
            quality_status=DataQualityStatus(rec.quality_status),
            dataset_version=rec.dataset_version,
        )

    @staticmethod
    def _curve_to_domain(rec: YieldCurveRecord) -> ReferenceYieldCurve:
        return ReferenceYieldCurve(
            curve_id=rec.id,
            curve_name=rec.curve_name,
            curve_version=rec.curve_version,
            currency=rec.currency,
            market=rec.market,
            curve_type=CurveType(rec.curve_type),
            yield_semantics=YieldSemantics(rec.yield_semantics),
            valuation_date=rec.valuation_date,
            source_id=rec.source_id,
            construction_method=CurveConstructionMethod(rec.construction_method),
            compounding_convention=CompoundingConvention(rec.compounding_convention),
            day_count_convention=DayCountConvention(rec.day_count_convention),
            nodes=tuple(
                YieldCurveNode(
                    tenor_years=n.tenor_years,
                    maturity_date=n.maturity_date,
                    yield_decimal=n.yield_decimal,
                    observation_id=n.observation_id,
                    source_id=n.source_id,
                )
                for n in rec.nodes
            ),
            created_at=rec.created_at,
        )

    @staticmethod
    def _spread_to_domain(rec: CreditSpreadObservationRecord) -> CreditSpreadObservation:
        return CreditSpreadObservation(
            spread_id=rec.id,
            issuer_or_bond_id=rec.issuer_or_bond_id,
            reference_curve_id=rec.reference_curve_id,
            observation_date=rec.observation_date,
            spread_bps=rec.spread_bps,
            spread_decimal=rec.spread_decimal,
            spread_type=SpreadType(rec.spread_type),
            currency=rec.currency,
            source_id=rec.source_id,
            data_timestamp=rec.data_timestamp,
            quality_status=DataQualityStatus(rec.quality_status),
        )
