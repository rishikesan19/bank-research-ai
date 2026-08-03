from bank_research_ai.ingestion.chunker import chunk_parsed_document, stable_chunk_id
from bank_research_ai.models import DocumentRecord


def record():
    return DocumentRecord(
        document_id="doc-1",
        company="HSBC Holdings",
        company_slug="hsbc",
        report_year=2025,
        expected_primary_currency="USD",
        detected_primary_currency="USD",
        original_file_name="hsbc.pdf",
        original_file_path="data/raw/hsbc.pdf",
        normalised_file_path="data/normalised/hsbc/2025/hsbc.pdf",
        file_size_bytes=100,
        page_count=1,
        sha256="a" * 64,
        validation_status="validated",
    )


def test_chunk_id_is_stable_and_sensitive():
    first = stable_chunk_id("a", 1, "Results", 0, "profit")
    assert first == stable_chunk_id("a", 1, "Results", 0, "profit")
    assert first != stable_chunk_id("a", 2, "Results", 0, "profit")


def test_table_chunk_is_atomic():
    parsed = {
        "pages": [
            {
                "page": 12,
                "text": "# Results\nNarrative context about results.\n\n"
                "| Metric | 2025 |\n|---|---|\n| CET1 ratio | 14.9% |",
            }
        ]
    }
    chunks = chunk_parsed_document(parsed, record(), chunk_size=100, chunk_overlap=10)
    table = next(chunk for chunk in chunks if chunk.metadata["content_type"] == "table")
    assert "| CET1 ratio | 14.9% |" in table.page_content
    assert table.metadata["page_start"] == 12
    assert table.metadata["unit"] == "percentages"
