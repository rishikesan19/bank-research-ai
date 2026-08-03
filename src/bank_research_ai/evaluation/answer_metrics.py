"""Deterministic portions of answer evaluation."""

import re
from decimal import Decimal, InvalidOperation


def citation_completeness(answer: str) -> float:
    factual_sentences = [
        sentence for sentence in re.split(r"(?<=[.!?])\s+", answer) if re.search(r"\d", sentence)
    ]
    if not factual_sentences:
        return 1.0
    cited = sum("[" in sentence and "]" in sentence for sentence in factual_sentences)
    return cited / len(factual_sentences)


def numerical_accuracy(actual: str, expected: str | None) -> float | None:
    if expected is None:
        return None
    numbers = re.findall(r"-?\d+(?:\.\d+)?", actual.replace(",", ""))
    expected_numbers = re.findall(r"-?\d+(?:\.\d+)?", expected.replace(",", ""))
    if not expected_numbers:
        return None
    try:
        return float(
            all(
                any(Decimal(number) == Decimal(target) for number in numbers)
                for target in expected_numbers
            )
        )
    except InvalidOperation:
        return 0.0
