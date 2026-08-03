"""Qdrant metadata filter generation."""

from qdrant_client import models


def build_qdrant_filter(
    companies: list[str] | None = None,
    years: list[int] | None = None,
    content_type: str | None = None,
    document_id: str | None = None,
) -> models.Filter | None:
    must: list[models.Condition] = []
    if companies:
        must.append(
            models.FieldCondition(key="metadata.company_slug", match=models.MatchAny(any=companies))
        )
    if years:
        must.append(
            models.FieldCondition(key="metadata.report_year", match=models.MatchAny(any=years))
        )
    if content_type:
        must.append(
            models.FieldCondition(
                key="metadata.content_type", match=models.MatchValue(value=content_type)
            )
        )
    if document_id:
        must.append(
            models.FieldCondition(
                key="metadata.document_id", match=models.MatchValue(value=document_id)
            )
        )
    return models.Filter(must=must) if must else None
