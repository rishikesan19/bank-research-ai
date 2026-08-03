"""Conservative structured financial-value extraction from retrieved text."""

import re
from decimal import Decimal

from bank_research_ai.ingestion.metadata_extractor import extract_currency, extract_unit
from bank_research_ai.models import FinancialValue, RetrievedChunk

NUMBER_RE = re.compile(r"(?P<negative>\()?[-+]?[\$£€]?\s*(?P<number>\d[\d,]*(?:\.\d+)?)\s*%?")


def extract_values(metric: str, chunks: list[RetrievedChunk]) -> list[FinancialValue]:
    values: list[FinancialValue] = []
    for chunk in chunks:
        for line in chunk.page_content.splitlines():
            if metric.lower() not in line.lower():
                continue
            matches = [
                match
                for match in NUMBER_RE.finditer(line)
                if match.group("number").replace(",", "") not in {"2023", "2024", "2025"}
            ]
            if not matches:
                continue
            match = matches[0]
            value = Decimal(match.group("number").replace(",", ""))
            if match.group("negative"):
                value = -value
            metadata = chunk.metadata
            values.append(
                FinancialValue(
                    metric=metric,
                    value=value,
                    currency=metadata.get("currency") or extract_currency(line),
                    unit=metadata.get("unit") or extract_unit(line),
                    company=metadata["company"],
                    report_year=int(metadata["report_year"]),
                    page=int(metadata["page_start"]),
                    document_id=metadata["document_id"],
                    source_text=line.strip(),
                )
            )
    return values
