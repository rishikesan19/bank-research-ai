"""Primary/fallback PDF parsing orchestration."""

from pathlib import Path

from bank_research_ai.config import Settings
from bank_research_ai.ingestion.docling_parser import parse_with_batched_docling
from bank_research_ai.ingestion.pymupdf_parser import parse_with_pymupdf


def parse_pdf(path: Path, settings: Settings) -> dict:
    if settings.parser_backend == "pymupdf":
        return parse_with_pymupdf(path)
    if settings.parser_backend != "local":
        raise ValueError("PARSER_BACKEND must be one of: local, pymupdf")
    return parse_with_batched_docling(path, settings)
