"""Repository boundary for vector retrieval."""

from typing import Protocol

from bank_research_ai.models import RetrievedChunk


class ChunkRepository(Protocol):
    def search(self, query: str, filters: dict, limit: int) -> list[RetrievedChunk]: ...
