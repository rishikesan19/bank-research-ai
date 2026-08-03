"""Safe comparison presentation rules."""

from bank_research_ai.finance.currency import CurrencyMismatchError
from bank_research_ai.models import FinancialValue


def validate_comparison(values: list[FinancialValue]) -> list[str]:
    warnings = []
    amount_currencies = {
        value.currency for value in values if value.currency and value.unit != "percentages"
    }
    if len(amount_currencies) > 1:
        warnings.append(
            "Values use different currencies and are shown separately; no currency conversion "
            "or absolute ranking was performed."
        )
    return warnings


def require_comparable(values: list[FinancialValue]) -> None:
    warnings = validate_comparison(values)
    if warnings:
        raise CurrencyMismatchError(warnings[0])
