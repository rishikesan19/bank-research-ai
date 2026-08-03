from decimal import Decimal

import pytest

from bank_research_ai.finance.calculations import (
    absolute_change,
    basis_point_change,
    percentage_change,
    percentage_point_change,
)
from bank_research_ai.finance.currency import CurrencyMismatchError
from bank_research_ai.finance.units import UnitMismatchError, normalise_amount
from bank_research_ai.ingestion.metadata_extractor import extract_currency, extract_unit
from bank_research_ai.models import FinancialValue


def value(amount, *, currency="GBP", unit="millions", year=2024):
    return FinancialValue(
        metric="net interest income",
        value=Decimal(str(amount)),
        currency=currency,
        unit=unit,
        company="Test Bank",
        report_year=year,
        page=1,
        document_id=f"doc-{year}",
        source_text="reported value",
    )


def test_currency_and_unit_extraction():
    assert extract_currency("Amounts are presented in USD millions") == "USD"
    assert extract_unit("Amounts are presented in USD millions") == "millions"
    assert extract_unit("CET1 ratio was 14.2%") == "percentages"


def test_unit_normalisation():
    assert normalise_amount(Decimal("2"), "billions", "millions") == Decimal("2000")


def test_cross_currency_rejected():
    with pytest.raises(CurrencyMismatchError):
        absolute_change(value(1, currency="GBP"), value(2, currency="USD"))


def test_percentage_change_handles_negative_old_value():
    result = percentage_change(value(-100), value(-50, year=2025))
    assert result.result == Decimal("50.0")
    assert result.result_unit == "percentages"


def test_percentage_point_change():
    old = value("13.2", unit="percentages")
    new = value("14.0", unit="percentages", year=2025)
    result = percentage_point_change(old, new)
    assert result.result == Decimal("0.8")
    assert result.result_unit == "percentage_points"
    assert basis_point_change(old, new).result == Decimal("80.0")


def test_absolute_change_normalises_units():
    old = value("1", unit="billions")
    new = value("1250", unit="millions", year=2025)
    result = absolute_change(old, new)
    assert result.result == Decimal("250")
    assert result.result_unit == "GBP millions"


def test_invalid_calculation_inputs():
    with pytest.raises(ValueError, match="undefined"):
        percentage_change(value(0), value(1))
    with pytest.raises(UnitMismatchError):
        normalise_amount(Decimal("1"), "percentages", "millions")
    with pytest.raises(UnitMismatchError):
        percentage_point_change(value(1), value(2))
