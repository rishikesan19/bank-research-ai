"""LangChain QdrantVectorStore construction and resumable batch ingestion."""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore

from bank_research_ai.config import Settings
from bank_research_ai.embeddings.bedrock_embeddings import RetryingBedrockEmbeddings
from bank_research_ai.vectorstore.collections import qdrant_client


def build_store(settings: Settings, embeddings: RetryingBedrockEmbeddings) -> QdrantVectorStore:
    return QdrantVectorStore(
        client=qdrant_client(settings),
        collection_name=settings.qdrant_collection,
        embedding=embeddings,
    )


def load_parsed_chunks(parsed_dir: Path) -> list[Document]:
    documents = []
    for path in parsed_dir.rglob("chunks.jsonl"):
        for line in path.read_text("utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                documents.append(
                    Document(
                        page_content=item["page_content"],
                        metadata=item["metadata"],
                        id=item["metadata"]["chunk_id"],
                    )
                )
    return documents


def ingest_chunks(
    settings: Settings,
    embeddings: RetryingBedrockEmbeddings,
    *,
    batch_size: int = 32,
    limit: int | None = None,
) -> dict[str, int]:
    documents = load_parsed_chunks(settings.parsed_dir)
    if limit:
        documents = documents[:limit]
    store = build_store(settings, embeddings)
    inserted = failures = 0
    client = qdrant_client(settings)
    for start in range(0, len(documents), batch_size):
        batch = documents[start : start + batch_size]
        ids = [str(document.id) for document in batch]
        existing = client.retrieve(
            collection_name=settings.qdrant_collection,
            ids=ids,
            with_payload=False,
            with_vectors=False,
        )
        existing_ids = {str(point.id) for point in existing}
        pending = [document for document in batch if str(document.id) not in existing_ids]
        if not pending:
            continue
        try:
            store.add_documents(pending, ids=[str(document.id) for document in pending])
            inserted += len(pending)
        except Exception:
            failures += len(pending)
    return {"discovered": len(documents), "inserted": inserted, "failures": failures}
