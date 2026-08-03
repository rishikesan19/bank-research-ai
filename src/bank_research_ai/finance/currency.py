"""Currency compatibility rules."""

from bank_research_ai.models import FinancialValue


class CurrencyMismatchError(ValueError):
    pass


def validate_currency_compatibility(values: list[FinancialValue]) -> str | None:
    currencies = {value.currency for value in values if value.currency}
    if len(currencies) > 1:
        raise CurrencyMismatchError(
            f"Cross-currency arithmetic is prohibited: {', '.join(sorted(currencies))}. "
            "Values must be presented separately; no conversion was performed."
        )
    return next(iter(currencies), None)
