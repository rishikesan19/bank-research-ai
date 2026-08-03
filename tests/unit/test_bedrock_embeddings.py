import math

from bank_research_ai.embeddings.bedrock_embeddings import (
    MAX_EMBEDDING_INPUT_CHARS,
    RetryingBedrockEmbeddings,
    _mean_normalized,
    _split_embedding_input,
)


class _FakeBedrockEmbeddings:
    def __init__(self):
        self.inputs: list[str] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.inputs.extend(texts)
        return [[1.0, 0.0] if index % 2 == 0 else [0.0, 1.0] for index, _ in enumerate(texts)]


def test_embedding_input_is_split_below_titan_limit():
    text = ("financial table row\n" * 8_000).strip()
    parts = _split_embedding_input(text)

    assert len(parts) > 1
    assert "".join(parts) == text
    assert all(len(part) <= MAX_EMBEDDING_INPUT_CHARS for part in parts)


def test_oversized_document_returns_one_mean_pooled_vector():
    adapter = object.__new__(RetryingBedrockEmbeddings)
    adapter.inner = _FakeBedrockEmbeddings()
    text = "x" * (MAX_EMBEDDING_INPUT_CHARS + 1)

    vectors = adapter.embed_documents([text])

    assert len(adapter.inner.inputs) == 2
    assert len(vectors) == 1
    assert vectors[0] == [1 / math.sqrt(2), 1 / math.sqrt(2)]


def test_normal_embedding_is_returned_unchanged():
    adapter = object.__new__(RetryingBedrockEmbeddings)
    adapter.inner = _FakeBedrockEmbeddings()

    assert adapter.embed_documents(["ordinary chunk"]) == [[1.0, 0.0]]


def test_mean_pool_rejects_inconsistent_dimensions():
    try:
        _mean_normalized([[1.0], [1.0, 2.0]])
    except ValueError as exc:
        assert "inconsistent dimensions" in str(exc)
    else:
        raise AssertionError("Expected inconsistent embeddings to fail")
