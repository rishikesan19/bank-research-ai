from bank_research_ai.models import QuestionType, RetrievedChunk
from bank_research_ai.retrieval.context_builder import select_diverse
from bank_research_ai.retrieval.filters import build_qdrant_filter
from bank_research_ai.retrieval.query_parser import parse_query


def test_query_classification_and_filters():
    parsed = parse_query("Compare Barclays and NatWest CET1 ratios in 2024.")
    assert parsed.question_type == QuestionType.MULTI_COMPANY
    assert parsed.companies == ["barclays", "natwest"]
    assert parsed.years == [2024]
    query_filter = build_qdrant_filter(parsed.companies, parsed.years)
    assert len(query_filter.must) == 2


def test_financial_change_classification():
    parsed = parse_query("How did Lloyds net interest income change between 2023 and 2025?")
    assert parsed.question_type == QuestionType.CALCULATION
    assert parsed.calculation_required


def test_near_duplicates_removed():
    chunks = [
        RetrievedChunk(
            chunk_id="1", page_content="Same text", metadata={"page_start": 1}, score=0.9
        ),
        RetrievedChunk(
            chunk_id="2", page_content="Same   text", metadata={"page_start": 2}, score=0.8
        ),
    ]
    assert len(select_diverse(chunks, 5)) == 1
