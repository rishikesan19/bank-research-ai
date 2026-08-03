"""Shared typed domain models."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class QuestionType(StrEnum):
    FACTUAL = "factual_lookup"
    MULTI_YEAR = "multi_year_comparison"
    MULTI_COMPANY = "multi_company_comparison"
    CALCULATION = "financial_calculation"
    RISK = "risk_analysis"
    COMMENTARY = "management_commentary"
    SUMMARY = "summarisation"
    UNSUPPORTED = "unsupported_or_out_of_scope"


class DocumentRecord(BaseModel):
    document_id: str
    company: str | None
    company_slug: str | None
    report_year: int | None
    expected_primary_currency: str | None
    detected_primary_currency: str | None
    original_file_name: str
    original_file_path: str
    normalised_file_path: str | None
    file_size_bytes: int
    page_count: int | None
    sha256: str | None
    validation_status: str
    detected_company_confidence: float = 0
    detected_year_confidence: float = 0
    duplicate_of: str | None = None
    notes: str = ""


class Citation(BaseModel):
    citation_id: str
    company: str
    report_year: int
    page: int
    section: str | None = None
    source_file: str
    chunk_id: str
    supporting_text: str

    def human(self) -> str:
        return f"[{self.company} | Annual Report {self.report_year} | Page {self.page}]"


class RetrievedChunk(BaseModel):
    chunk_id: str
    page_content: str
    metadata: dict
    score: float = 0


class FinancialValue(BaseModel):
    metric: str
    value: Decimal
    currency: str | None = None
    unit: str | None = None
    company: str
    report_year: int
    page: int
    document_id: str
    source_text: str


class CalculationResult(BaseModel):
    operation: str
    formula: str
    inputs: list[FinancialValue]
    result: Decimal | None = None
    result_unit: str | None = None
    warnings: list[str] = Field(default_factory=list)


class ClassificationResult(BaseModel):
    question_type: QuestionType
    companies: list[str] = Field(default_factory=list)
    years: list[int] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=list)
    calculation_required: bool = False
    confidence: float = Field(ge=0, le=1)


class AnswerResult(BaseModel):
    answer: str
    question_type: QuestionType
    citations: list[Citation] = Field(default_factory=list)
    calculation: CalculationResult | None = None
    confidence: float = 0
    warnings: list[str] = Field(default_factory=list)
    retrieval_time_ms: float = 0
    generation_time_ms: float = 0
    cached: bool = False
    evidence: list[RetrievedChunk] = Field(default_factory=list)
