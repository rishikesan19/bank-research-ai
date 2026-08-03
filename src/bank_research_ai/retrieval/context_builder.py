"""De-duplicate and diversify evidence across reports and pages."""

from bank_research_ai.models import RetrievedChunk


def select_diverse(chunks: list[RetrievedChunk], limit: int) -> list[RetrievedChunk]:
    seen_ids: set[str] = set()
    seen_text: set[str] = set()
    selected: list[RetrievedChunk] = []
    for chunk in chunks:
        fingerprint = " ".join(chunk.page_content.lower().split())[:300]
        if chunk.chunk_id in seen_ids or fingerprint in seen_text:
            continue
        selected.append(chunk)
        seen_ids.add(chunk.chunk_id)
        seen_text.add(fingerprint)
        if len(selected) >= limit:
            break
    return selected
