"""Approved deterministic operations; LLMs never execute arithmetic."""

from decimal import Decimal

from bank_research_ai.finance.currency import validate_currency_compatibility
from bank_research_ai.finance.units import (
    UnitMismatchError,
    compatible_units,
    normalise_amount,
)
from bank_research_ai.models import CalculationResult, FinancialValue

HUNDRED = Decimal(100)


def absolute_change(old: FinancialValue, new: FinancialValue) -> CalculationResult:
    currency = validate_currency_compatibility([old, new])
    if not compatible_units(old.unit, new.unit):
        raise UnitMismatchError(f"Incompatible units: {old.unit} and {new.unit}")
    target_unit = new.unit or old.unit or "units"
    old_value = normalise_amount(old.value, old.unit, target_unit)
    new_value = normalise_amount(new.value, new.unit, target_unit)
    result = new_value - old_value
    return CalculationResult(
        operation="absolute_change",
        formula="new - old",
        inputs=[old, new],
        result=result,
        result_unit=f"{currency or ''} {target_unit}".strip(),
    )


def percentage_change(old: FinancialValue, new: FinancialValue) -> CalculationResult:
    validate_currency_compatibility([old, new])
    if not compatible_units(old.unit, new.unit):
        raise UnitMismatchError(f"Incompatible units: {old.unit} and {new.unit}")
    target = new.unit or old.unit or "units"
    old_value = normalise_amount(old.value, old.unit, target)
    new_value = normalise_amount(new.value, new.unit, target)
    if old_value == 0:
        raise ValueError("Percentage change is undefined when the old value is zero")
    result = ((new_value - old_value) / abs(old_value)) * HUNDRED
    return CalculationResult(
        operation="percentage_change",
        formula="((new - old) / abs(old)) × 100",
        inputs=[old, new],
        result=result,
        result_unit="percentages",
    )


def percentage_point_change(old: FinancialValue, new: FinancialValue) -> CalculationResult:
    if old.unit != "percentages" or new.unit != "percentages":
        raise UnitMismatchError("Percentage-point change requires two percentage inputs")
    result = new.value - old.value
    return CalculationResult(
        operation="percentage_point_change",
        formula="new percentage - old percentage",
        inputs=[old, new],
        result=result,
        result_unit="percentage_points",
    )


def basis_point_change(old: FinancialValue, new: FinancialValue) -> CalculationResult:
    pp = percentage_point_change(old, new)
    return pp.model_copy(
        update={
            "operation": "basis_point_change",
            "formula": "(new percentage - old percentage) × 100",
            "result": pp.result * HUNDRED if pp.result is not None else None,
            "result_unit": "basis_points",
        }
    )
