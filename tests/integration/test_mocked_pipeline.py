from bank_research_ai.generation.citation_validator import citation_from_chunk
from bank_research_ai.graph.workflow import build_workflow
from bank_research_ai.models import RetrievedChunk


class MockRetriever:
    def retrieve(self, question, **kwargs):
        del question, kwargs
        return [
            RetrievedChunk(
                chunk_id="c1",
                page_content="HSBC reported a CET1 ratio of 14.2%.",
                score=0.9,
                metadata={
                    "company": "HSBC Holdings",
                    "company_slug": "hsbc",
                    "report_year": 2025,
                    "page_start": 10,
                    "page_end": 10,
                    "section": "Capital",
                    "source_file": "hsbc.pdf",
                },
            )
        ]


class MockGenerator:
    def generate(self, question, chunks, calculation):
        del question, calculation
        citation = citation_from_chunk(chunks[0], 1)
        return f"HSBC reported 14.2%. {citation.human()}", [citation], 1.0


def test_complete_graph_with_mocked_models():
    workflow = build_workflow(MockRetriever(), MockGenerator())
    result = workflow.invoke(
        {
            "question": "What was HSBC CET1 ratio in 2025?",
            "selected_companies": [],
            "selected_years": [],
            "retry_count": 0,
            "warnings": [],
        }
    )
    assert "14.2%" in result["generated_answer"]
    assert result["citations"]
    assert result["confidence"] > 0.5
