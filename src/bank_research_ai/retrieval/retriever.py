"""LangChain/Qdrant retrieval with scores, filters, reranking, and diversity."""

from bank_research_ai.config import Settings
from bank_research_ai.models import RetrievedChunk
from bank_research_ai.retrieval.context_builder import select_diverse
from bank_research_ai.retrieval.filters import build_qdrant_filter
from bank_research_ai.retrieval.query_parser import parse_query
from bank_research_ai.retrieval.reranker import rerank


class FinanceRetriever:
    def __init__(self, store, settings: Settings):
        self.store = store
        self.settings = settings

    def retrieve(
        self,
        question: str,
        *,
        companies: list[str] | None = None,
        years: list[int] | None = None,
        content_type: str | None = None,
        document_id: str | None = None,
    ) -> list[RetrievedChunk]:
        parsed = parse_query(question)
        companies = companies or parsed.companies
        years = years or parsed.years
        query_filter = build_qdrant_filter(companies, years, content_type, document_id)
        pairs = self.store.similarity_search_with_score(
            question, k=self.settings.top_k, filter=query_filter
        )
        chunks = [
            RetrievedChunk(
                chunk_id=document.metadata["chunk_id"],
                page_content=document.page_content,
                metadata=document.metadata,
                score=float(score),
            )
            for document, score in pairs
            if float(score) >= self.settings.min_retrieval_score
        ]
        if self.settings.enable_reranking:
            chunks = rerank(
                question,
                chunks,
                companies=companies,
                years=years,
                metrics=parsed.metrics,
                numerical=parsed.calculation_required,
            )
        else:
            chunks.sort(key=lambda item: item.score, reverse=True)
        return select_diverse(chunks, self.settings.final_context_chunks)
