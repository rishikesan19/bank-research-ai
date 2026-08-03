"""Financial answer consistency checks."""

from bank_research_ai.models import CalculationResult


def validate_calculation(result: CalculationResult | None) -> list[str]:
    if result is None:
        return []
    warnings = list(result.warnings)
    if not result.inputs:
        warnings.append("Calculation has no cited source inputs.")
    if result.result is None:
        warnings.append("Calculation did not produce a result.")
    return warnings
