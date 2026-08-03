"""HTTP request/response contracts."""

from typing import Any

from pydantic import BaseModel, Field, field_validator

from bank_research_ai.models import CalculationResult, Citation, QuestionType, RetrievedChunk


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    companies: list[str] = Field(default_factory=list)
    years: list[int] = Field(default_factory=list)
    session_id: str | None = Field(default=None, max_length=128)
    include_evidence: bool = True

    @field_validator("years")
    @classmethod
    def supported_years(cls, years: list[int]) -> list[int]:
        invalid = set(years) - {2023, 2024, 2025}
        if invalid:
            raise ValueError(f"Unsupported report years: {sorted(invalid)}")
        return years

    @field_validator("companies")
    @classmethod
    def supported_companies(cls, companies: list[str]) -> list[str]:
        supported = {"barclays", "hsbc", "lloyds", "natwest", "standard_chartered"}
        invalid = set(companies) - supported
        if invalid:
            raise ValueError(f"Unsupported companies: {sorted(invalid)}")
        return companies


class ChatResponse(BaseModel):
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


class EvaluationRequest(BaseModel):
    limit: int | None = Field(default=None, ge=1, le=1000)


class HealthResponse(BaseModel):
    status: str
    dependencies: dict[str, Any] = Field(default_factory=dict)
