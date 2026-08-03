"""Safe Qdrant collection lifecycle."""

from qdrant_client import QdrantClient, models

from bank_research_ai.config import Settings


def qdrant_client(settings: Settings) -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None)


def create_collection(settings: Settings, dimension: int) -> bool:
    client = qdrant_client(settings)
    if client.collection_exists(settings.qdrant_collection):
        return False
    client.create_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
    )
    for field, schema in (
        ("metadata.company_slug", models.PayloadSchemaType.KEYWORD),
        ("metadata.report_year", models.PayloadSchemaType.INTEGER),
        ("metadata.content_type", models.PayloadSchemaType.KEYWORD),
        ("metadata.document_id", models.PayloadSchemaType.KEYWORD),
    ):
        client.create_payload_index(
            collection_name=settings.qdrant_collection,
            field_name=field,
            field_schema=schema,
        )
    return True


def collection_status(settings: Settings) -> dict:
    client = qdrant_client(settings)
    if not client.collection_exists(settings.qdrant_collection):
        return {"exists": False, "collection": settings.qdrant_collection}
    info = client.get_collection(settings.qdrant_collection)
    return {
        "exists": True,
        "collection": settings.qdrant_collection,
        "points_count": info.points_count,
        "status": str(info.status),
    }


def clear_collection(settings: Settings) -> None:
    client = qdrant_client(settings)
    if client.collection_exists(settings.qdrant_collection):
        client.delete_collection(settings.qdrant_collection)
