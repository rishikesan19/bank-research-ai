import uuid

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models


class TinyEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [[float("cet1" in text.lower()), 1.0, 0.0] for text in texts]

    def embed_query(self, text):
        return [float("cet1" in text.lower()), 1.0, 0.0]


def test_qdrant_in_memory_insert_and_retrieve():
    client = QdrantClient(":memory:")
    client.create_collection(
        "reports",
        vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE),
    )
    store = QdrantVectorStore(client=client, collection_name="reports", embedding=TinyEmbeddings())
    store.add_documents(
        [
            Document(
                page_content="HSBC CET1 ratio was 14.2%",
                metadata={"company_slug": "hsbc", "report_year": 2025},
            )
        ],
        ids=[str(uuid.uuid4())],
    )
    results = store.similarity_search("CET1 ratio", k=1)
    assert results[0].metadata["company_slug"] == "hsbc"
