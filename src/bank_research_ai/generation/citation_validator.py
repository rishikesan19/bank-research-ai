"""Citation construction and deterministic provenance validation."""

import re

from bank_research_ai.models import Citation, RetrievedChunk

CITATION_RE = re.compile(r"\[[^|\]]+\s*\|\s*Annual Report \d{4}\s*\|\s*Page \d+\]")


def citation_from_chunk(chunk: RetrievedChunk, index: int) -> Citation:
    metadata = chunk.metadata
    return Citation(
        citation_id=f"cite-{index}",
        company=metadata["company"],
        report_year=int(metadata["report_year"]),
        page=int(metadata["page_start"]),
        section=metadata.get("section"),
        source_file=metadata["source_file"],
        chunk_id=chunk.chunk_id,
        supporting_text=chunk.page_content[:500],
    )


def validate_citations(
    answer: str, citations: list[Citation], retrieved: list[RetrievedChunk]
) -> tuple[list[Citation], list[str]]:
    retrieved_by_id = {chunk.chunk_id: chunk for chunk in retrieved}
    valid = []
    warnings = []
    for citation in citations:
        chunk = retrieved_by_id.get(citation.chunk_id)
        if not chunk:
            warnings.append(f"Removed citation {citation.citation_id}: chunk was not retrieved.")
            continue
        metadata = chunk.metadata
        if (
            metadata.get("company") != citation.company
            or int(metadata.get("report_year")) != citation.report_year
            or not (
                int(metadata.get("page_start")) <= citation.page <= int(metadata.get("page_end"))
            )
        ):
            warnings.append(f"Removed citation {citation.citation_id}: provenance mismatch.")
            continue
        valid.append(citation)
    if answer and not CITATION_RE.search(answer):
        warnings.append("Generated answer contains no human-readable source citation.")
    return valid, warnings
