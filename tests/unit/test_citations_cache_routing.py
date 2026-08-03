from bank_research_ai.cache.answer_cache import build_cache_key, normalise_question
from bank_research_ai.generation.citation_validator import (
    citation_from_chunk,
    validate_citations,
)
from bank_research_ai.graph.nodes import execute_calculation, plan_calculation
from bank_research_ai.graph.routing import after_grade
from bank_research_ai.models import RetrievedChunk


def chunk():
    return RetrievedChunk(
        chunk_id="chunk-1",
        page_content="CET1 ratio was 14.2%.",
        score=0.9,
        metadata={
            "company": "HSBC Holdings",
            "report_year": 2025,
            "page_start": 128,
            "page_end": 128,
            "section": "Capital",
            "source_file": "hsbc.pdf",
        },
    )


def test_citation_format_and_validation():
    evidence = chunk()
    citation = citation_from_chunk(evidence, 1)
    assert citation.human() == "[HSBC Holdings | Annual Report 2025 | Page 128]"
    valid, warnings = validate_citations(citation.human(), [citation], [evidence])
    assert valid == [citation]
    assert not warnings
    invalid = citation.model_copy(update={"company": "Wrong Bank"})
    valid, warnings = validate_citations("No citation", [invalid], [evidence])
    assert not valid
    assert len(warnings) == 2


def test_cache_key_is_normalised_and_versioned():
    common = {
        "companies": ["hsbc"],
        "years": [2025],
        "retrieval_config": {"top_k": 12},
        "model_id": "model",
        "prompt_version": "v1",
    }
    first = build_cache_key(question="  Profit   before tax? ", collection_version="1", **common)
    second = build_cache_key(question="profit before tax?", collection_version="1", **common)
    changed = build_cache_key(question="profit before tax?", collection_version="2", **common)
    assert normalise_question(" A  B ") == "a b"
    assert first == second
    assert first != changed


def test_graph_routing():
    assert after_grade({"evidence_sufficient": True, "calculation_required": False}) == (
        "generate_answer"
    )
    assert after_grade({"evidence_sufficient": False, "retry_count": 1}) == "rewrite_query"
    assert after_grade({"evidence_sufficient": False, "retry_count": 2}) == ("prepare_abstention")


def test_graph_executes_approved_calculation():
    chunks = []
    for year, amount in ((2023, 100), (2025, 120)):
        chunks.append(
            RetrievedChunk(
                chunk_id=str(year),
                page_content=f"Net interest income was £{amount} million.",
                metadata={
                    "company": "Lloyds Banking Group",
                    "company_slug": "lloyds",
                    "report_year": year,
                    "page_start": 1,
                    "document_id": str(year),
                },
            )
        )
    state = {
        "question": "Calculate the percentage change in net interest income.",
        "extracted_metrics": ["net interest income"],
        "retrieved_chunks": chunks,
        "selected_companies": ["lloyds"],
        "selected_years": [2023, 2025],
        "warnings": [],
    }
    state.update(plan_calculation(state))
    result = execute_calculation(state)
    assert result["calculation_result"].result == 20
