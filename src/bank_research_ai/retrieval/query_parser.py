"""Hybrid deterministic parsing used before optional structured LLM classification."""

from __future__ import annotations

import re

from bank_research_ai.models import ClassificationResult, QuestionType

BANK_ALIASES = {
    "barclays": ("barclays",),
    "hsbc": ("hsbc", "hdfc"),
    "lloyds": ("lloyds", "lloyds banking group"),
    "natwest": ("natwest", "natwest group"),
    "standard_chartered": ("standard chartered", "standard_chartered"),
}
METRICS = (
    "profit before tax",
    "cet1 ratio",
    "net interest income",
    "net interest margin",
    "cost-to-income ratio",
    "return on tangible equity",
    "impairment charges",
    "loan growth",
    "deposit growth",
)


def parse_query(question: str) -> ClassificationResult:
    lower = question.lower()
    companies = [
        slug for slug, aliases in BANK_ALIASES.items() if any(alias in lower for alias in aliases)
    ]
    years = sorted({int(value) for value in re.findall(r"\b(2023|2024|2025)\b", lower)})
    metrics = [metric for metric in METRICS if metric in lower]
    calculation = any(
        phrase in lower
        for phrase in ("change", "increase", "decrease", "growth", "percentage point")
    )
    if any(term in lower for term in ("stock price", "buy", "sell", "investment advice")):
        question_type = QuestionType.UNSUPPORTED
    elif any(term in lower for term in ("risk", "credit risk")):
        question_type = QuestionType.RISK
    elif any(term in lower for term in ("commentary", "why", "interest rates")):
        question_type = QuestionType.COMMENTARY
    elif calculation:
        question_type = QuestionType.CALCULATION
    elif len(companies) > 1:
        question_type = QuestionType.MULTI_COMPANY
    elif len(years) > 1:
        question_type = QuestionType.MULTI_YEAR
    elif any(term in lower for term in ("summarise", "summarize", "overview")):
        question_type = QuestionType.SUMMARY
    else:
        question_type = QuestionType.FACTUAL
    return ClassificationResult(
        question_type=question_type,
        companies=companies,
        years=years,
        metrics=metrics,
        calculation_required=calculation,
        confidence=0.8 if companies or years or metrics else 0.6,
    )
