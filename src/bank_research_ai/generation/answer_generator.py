"""Grounded LangChain runnable for answer generation."""

from __future__ import annotations

import json
from time import perf_counter

from langchain_core.output_parsers import StrOutputParser

from bank_research_ai.generation.citation_validator import citation_from_chunk
from bank_research_ai.generation.prompts import ANSWER_PROMPT
from bank_research_ai.models import CalculationResult, Citation, RetrievedChunk


def format_context(chunks: list[RetrievedChunk]) -> tuple[str, list[Citation]]:
    citations = [citation_from_chunk(chunk, index + 1) for index, chunk in enumerate(chunks)]
    blocks = [
        f"{citation.human()}\n{chunk.page_content}"
        for citation, chunk in zip(citations, chunks, strict=True)
    ]
    return "\n\n---\n\n".join(blocks), citations


class AnswerGenerator:
    def __init__(self, model):
        self.chain = ANSWER_PROMPT | model | StrOutputParser()

    def generate(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        calculation: CalculationResult | None = None,
    ) -> tuple[str, list[Citation], float]:
        if not chunks:
            return (
                "The available annual reports do not contain enough evidence "
                "to answer this question.",
                [],
                0,
            )
        context, citations = format_context(chunks)
        started = perf_counter()
        answer = self.chain.invoke(
            {
                "question": question,
                "context": context,
                "calculation": json.dumps(
                    calculation.model_dump(mode="json") if calculation else None
                ),
            }
        )
        return answer, citations, (perf_counter() - started) * 1000
