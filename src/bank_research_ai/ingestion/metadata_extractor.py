"""Extract local currency/unit hints without assuming company defaults."""

import re

CURRENCY_PATTERNS = {
    "GBP": re.compile(r"(?:£|\bGBP\b|\bpounds? sterling\b)", re.I),
    "USD": re.compile(r"(?:\$|\bUSD\b|\bUS dollars?\b)", re.I),
    "EUR": re.compile(r"(?:€|\bEUR\b|\beuros?\b)", re.I),
}
UNIT_PATTERNS = [
    ("billions", re.compile(r"\b(?:in\s+)?billions?\b|\bbn\b", re.I)),
    ("millions", re.compile(r"\b(?:in\s+)?millions?\b|\bm\b", re.I)),
    ("thousands", re.compile(r"\b(?:in\s+)?thousands?\b|\b000s\b", re.I)),
    ("basis_points", re.compile(r"\bbasis points?\b|\bbps?\b", re.I)),
    ("percentages", re.compile(r"%|\bpercent(?:age)?\b", re.I)),
]


def extract_currency(text: str) -> str | None:
    matches = [code for code, pattern in CURRENCY_PATTERNS.items() if pattern.search(text[:1000])]
    return matches[0] if len(matches) == 1 else None


def extract_unit(text: str) -> str | None:
    for unit, pattern in UNIT_PATTERNS:
        if pattern.search(text[:1000]):
            return unit
    return None


def infer_section(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip().lstrip("#").strip()
        if 3 <= len(stripped) <= 120 and (
            line.lstrip().startswith("#") or (stripped.isupper() and len(stripped.split()) <= 12)
        ):
            return stripped
    return "Unspecified"
