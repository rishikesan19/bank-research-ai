"""Retrying Amazon Bedrock embeddings adapter."""

from __future__ import annotations

import math

from botocore.exceptions import ClientError, NoCredentialsError
from langchain_aws import BedrockEmbeddings
from langchain_core.embeddings import Embeddings
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from bank_research_ai.config import Settings


class BedrockConfigurationError(RuntimeError):
    pass


MAX_EMBEDDING_INPUT_CHARS = 48_000
RETRYABLE_BEDROCK_ERROR_CODES = {
    "InternalServerException",
    "ModelNotReadyException",
    "ModelTimeoutException",
    "ServiceUnavailableException",
    "ThrottlingException",
}


def humanise_bedrock_error(exc: Exception) -> str:
    if isinstance(exc, NoCredentialsError):
        return "AWS credentials were not found. Configure the named profile or an IAM role."
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "Unknown")
        messages = {
            "AccessDeniedException": (
                "Bedrock access was denied; verify IAM permissions and model access."
            ),
            "ValidationException": "Bedrock rejected the request; verify model ID and region.",
            "ThrottlingException": "Bedrock throttled the request after retries.",
        }
        return messages.get(code, f"Bedrock request failed ({code}).")
    return f"Bedrock request failed: {type(exc).__name__}: {exc}"


def _is_retryable_bedrock_error(exc: BaseException) -> bool:
    if not isinstance(exc, ClientError):
        return False
    code = exc.response.get("Error", {}).get("Code", "")
    return code in RETRYABLE_BEDROCK_ERROR_CODES


class RetryingBedrockEmbeddings(Embeddings):
    def __init__(self, settings: Settings):
        if not settings.bedrock_embedding_model_id:
            raise BedrockConfigurationError("BEDROCK_EMBEDDING_MODEL_ID is not configured")
        self.inner = BedrockEmbeddings(
            model_id=settings.bedrock_embedding_model_id,
            region_name=settings.aws_region,
            credentials_profile_name=settings.aws_profile or None,
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed every document, safely pooling inputs above Titan's size limit."""
        parts_by_text = [_split_embedding_input(text) for text in texts]
        flat_parts = [part for parts in parts_by_text for part in parts]
        flat_vectors = self._embed_parts(flat_parts)

        vectors: list[list[float]] = []
        offset = 0
        for parts in parts_by_text:
            part_vectors = flat_vectors[offset : offset + len(parts)]
            offset += len(parts)
            vectors.append(
                part_vectors[0] if len(part_vectors) == 1 else _mean_normalized(part_vectors)
            )
        return vectors

    @retry(
        retry=retry_if_exception(_is_retryable_bedrock_error),
        wait=wait_exponential_jitter(initial=1, max=30),
        stop=stop_after_attempt(5),
        reraise=True,
    )
    def _embed_parts(self, texts: list[str]) -> list[list[float]]:
        return self.inner.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.inner.embed_query(text)

    def dimension(self) -> int:
        return len(self.embed_query("Bank annual report embedding dimension probe"))


def _split_embedding_input(text: str, max_chars: int = MAX_EMBEDDING_INPUT_CHARS) -> list[str]:
    """Split at a nearby line/word boundary while staying below the API limit."""
    if len(text) <= max_chars:
        return [text]

    parts: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            line_break = text.rfind("\n", start + max_chars // 2, end)
            word_break = text.rfind(" ", start + max_chars // 2, end)
            boundary = max(line_break, word_break)
            if boundary >= 0:
                end = boundary + 1
        parts.append(text[start:end])
        start = end
    return parts


def _mean_normalized(vectors: list[list[float]]) -> list[float]:
    """Mean-pool segment vectors and L2-normalize the resulting document vector."""
    if not vectors or not vectors[0]:
        raise ValueError("Bedrock returned an empty embedding")
    dimension = len(vectors[0])
    if any(len(vector) != dimension for vector in vectors):
        raise ValueError("Bedrock returned embeddings with inconsistent dimensions")
    pooled = [sum(vector[index] for vector in vectors) / len(vectors) for index in range(dimension)]
    norm = math.sqrt(sum(value * value for value in pooled))
    return [value / norm for value in pooled] if norm else pooled
