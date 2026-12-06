"""Dedicated yield curve interpolation with explicit extrapolation policy."""

from decimal import Decimal

from bondiq.market_data.domain import ReferenceYieldCurve
from bondiq.market_data.enums import InterpolationMethod, YieldSemantics
from bondiq.market_data.exceptions import InterpolationError


def interpolate_yield(
    curve: ReferenceYieldCurve,
    target_tenor_years: Decimal,
    *,
    method: InterpolationMethod = InterpolationMethod.LINEAR,
    allow_extrapolation: bool = False,
) -> Decimal:
    """Interpolate a yield at target_tenor_years from an immutable ReferenceYieldCurve."""
    if (
        isinstance(target_tenor_years, bool)
        or not isinstance(target_tenor_years, Decimal)
        or not target_tenor_years.is_finite()
        or target_tenor_years <= Decimal("0")
    ):
        raise InterpolationError(
            f"target_tenor_years must be a finite positive Decimal, got {target_tenor_years!r}"
        )

    if not curve.nodes:
        raise InterpolationError("Cannot interpolate on an empty curve")

    if (
        method == InterpolationMethod.LINEAR_CONTINUOUS_ZERO
        and curve.yield_semantics == YieldSemantics.PAR_YIELD
    ):
        raise InterpolationError(
            "LINEAR_CONTINUOUS_ZERO interpolation cannot be applied to PAR_YIELD curves"
        )

    # Exact node lookup
    for node in curve.nodes:
        if node.tenor_years == target_tenor_years:
            return node.yield_decimal

    first = curve.nodes[0]
    last = curve.nodes[-1]

    if target_tenor_years < first.tenor_years:
        if not allow_extrapolation:
            raise InterpolationError(
                f"Target tenor {target_tenor_years}Y is below minimum curve tenor "
                f"{first.tenor_years}Y and extrapolation is disabled"
            )
        return first.yield_decimal

    if target_tenor_years > last.tenor_years:
        if not allow_extrapolation:
            raise InterpolationError(
                f"Target tenor {target_tenor_years}Y exceeds maximum curve tenor "
                f"{last.tenor_years}Y and extrapolation is disabled"
            )
        return last.yield_decimal

    for idx in range(len(curve.nodes) - 1):
        left = curve.nodes[idx]
        right = curve.nodes[idx + 1]
        if left.tenor_years < target_tenor_years < right.tenor_years:
            weight = (target_tenor_years - left.tenor_years) / (
                right.tenor_years - left.tenor_years
            )
            if method == InterpolationMethod.LINEAR:
                return left.yield_decimal + (right.yield_decimal - left.yield_decimal) * weight
            if method == InterpolationMethod.LINEAR_CONTINUOUS_ZERO:
                z1_t1 = left.yield_decimal * left.tenor_years
                z2_t2 = right.yield_decimal * right.tenor_years
                interpolated_zt = z1_t1 + (z2_t2 - z1_t1) * weight
                return interpolated_zt / target_tenor_years
            raise InterpolationError(f"Unsupported interpolation method: {method!r}")

    raise InterpolationError(f"Failed to bracket target tenor {target_tenor_years}Y")
