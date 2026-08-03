"""Unit normalisation using Decimal-safe scale factors."""

from decimal import Decimal

SCALES = {
    "units": Decimal(1),
    "thousands": Decimal(1_000),
    "millions": Decimal(1_000_000),
    "billions": Decimal(1_000_000_000),
}
RATIO_UNITS = {"percentages", "percentage_points", "basis_points"}


class UnitMismatchError(ValueError):
    pass


def normalise_amount(value: Decimal, unit: str | None, target: str) -> Decimal:
    source = unit or "units"
    if source not in SCALES or target not in SCALES:
        raise UnitMismatchError(f"Cannot normalise {source!r} to {target!r}")
    return value * SCALES[source] / SCALES[target]


def compatible_units(left: str | None, right: str | None) -> bool:
    left = left or "units"
    right = right or "units"
    return (left in SCALES and right in SCALES) or left == right
