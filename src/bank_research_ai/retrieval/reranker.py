"""Replaceable heuristic reranker."""

import re

from bank_research_ai.models import RetrievedChunk


def rerank(
    question: str,
    chunks: list[RetrievedChunk],
    *,
    companies: list[str],
    years: list[int],
    metrics: list[str],
    numerical: bool,
) -> list[RetrievedChunk]:
    query_terms = set(re.findall(r"\w+", question.lower()))
    for chunk in chunks:
        metadata = chunk.metadata
        text_terms = set(re.findall(r"\w+", chunk.page_content.lower()))
        keyword = len(query_terms & text_terms) / max(len(query_terms), 1)
        bonus = 0.0
        bonus += 0.15 if metadata.get("company_slug") in companies else 0
        bonus += 0.1 if metadata.get("report_year") in years else 0
        bonus += 0.12 if any(metric in chunk.page_content.lower() for metric in metrics) else 0
        bonus += 0.08 if numerical and metadata.get("content_type") == "table" else 0
        chunk.score = min(1.0, chunk.score * 0.7 + keyword * 0.3 + bonus)
    return sorted(chunks, key=lambda item: item.score, reverse=True)
