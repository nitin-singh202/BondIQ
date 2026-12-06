"""Deterministic batch bond-pricing service with error isolation and schedule reuse."""

import time
from collections.abc import Sequence

from bondiq.analytics.domain import (
    BatchPricingItemRequest,
    BatchPricingItemResult,
    BatchPricingResult,
    validate_finite_decimal,
)
from bondiq.analytics.exceptions import BatchPricingError
from bondiq.analytics.performance import (
    DEFAULT_MAX_BATCH_SIZE,
    get_cached_schedule_and_cash_flows,
)
from bondiq.domain import BondDomainError
from bondiq.pricing import calculate_risk_metrics, price_bond


def price_bond_batch(
    items: Sequence[BatchPricingItemRequest],
    *,
    max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
    use_cache: bool = True,
) -> BatchPricingResult:
    """Price a batch of bonds deterministically in input order with per-item error isolation."""
    if max_batch_size <= 0:
        raise BatchPricingError("max_batch_size must be strictly positive")

    total = len(items)
    if total == 0:
        raise BatchPricingError("Batch pricing request must contain at least one item")
    if total > max_batch_size:
        raise BatchPricingError(
            f"Batch size ({total}) exceeds configured limit ({max_batch_size})"
        )

    t0 = time.perf_counter()
    results: list[BatchPricingItemResult] = []
    succeeded = 0
    failed = 0

    for idx, item in enumerate(items):
        try:
            validate_finite_decimal(item.annual_yield, "annual_yield")
            if use_cache:
                schedule, cash_flows = get_cached_schedule_and_cash_flows(item.bond)
            else:
                schedule = None
                cash_flows = None

            price_res = price_bond(
                item.bond,
                item.settlement_date,
                item.annual_yield,
                schedule=schedule,
                cash_flows=cash_flows,
            )
            risk_res = None
            if item.include_risk_metrics:
                risk_res = calculate_risk_metrics(
                    item.bond,
                    item.settlement_date,
                    item.annual_yield,
                    schedule=schedule,
                    cash_flows=cash_flows,
                )

            results.append(
                BatchPricingItemResult(
                    index=idx,
                    item_id=item.item_id,
                    bond_id=item.bond.bond_id,
                    status="success",
                    price=price_res,
                    risk=risk_res,
                )
            )
            succeeded += 1
        except BondDomainError as exc:
            results.append(
                BatchPricingItemResult(
                    index=idx,
                    item_id=item.item_id,
                    bond_id=item.bond.bond_id,
                    status="error",
                    error_code=type(exc).__name__,
                    error_message=str(exc),
                )
            )
            failed += 1
        except (ValueError, ArithmeticError) as exc:
            results.append(
                BatchPricingItemResult(
                    index=idx,
                    item_id=item.item_id,
                    bond_id=item.bond.bond_id,
                    status="error",
                    error_code=type(exc).__name__,
                    error_message=str(exc),
                )
            )
            failed += 1

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return BatchPricingResult(
        total_items=total,
        succeeded_count=succeeded,
        failed_count=failed,
        elapsed_ms=elapsed_ms,
        items=tuple(results),
    )
