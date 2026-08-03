"""LangGraph state contract."""

from typing import TypedDict

from bank_research_ai.models import CalculationResult, Citation, RetrievedChunk


class RAGState(TypedDict, total=False):
    question: str
    session_id: str
    selected_companies: list[str]
    selected_years: list[int]
    question_type: str
    extracted_metrics: list[str]
    retrieval_query: str
    retrieved_chunks: list[RetrievedChunk]
    evidence_sufficient: bool
    calculation_required: bool
    calculation_plan: dict
    calculation_result: CalculationResult | None
    generated_answer: str
    citations: list[Citation]
    confidence: float
    warnings: list[str]
    retry_count: int
    retrieval_time_ms: float
    generation_time_ms: float
