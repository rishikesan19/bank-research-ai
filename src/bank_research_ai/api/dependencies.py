"""Lazy runtime construction and dependency health state."""

import secrets
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from bank_research_ai.cache.answer_cache import AnswerCache
from bank_research_ai.cache.redis_client import ResilientRedis
from bank_research_ai.cache.session_store import SessionStore
from bank_research_ai.config import Settings, get_settings

SettingsDependency = Annotated[Settings, Depends(get_settings)]


def require_api_key(
    settings: SettingsDependency,
    supplied_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> None:
    """Require the shared key when configured, and always in production."""
    expected_key = settings.api_key
    authentication_enabled = settings.app_env.lower() == "production" or bool(expected_key)
    if not authentication_enabled:
        return
    if (
        not expected_key
        or not supplied_key
        or not secrets.compare_digest(expected_key, supplied_key)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
        )


class Runtime:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.redis = ResilientRedis(settings.redis_url)
        self.answer_cache = AnswerCache(self.redis, settings.cache_ttl_seconds)
        self.sessions = SessionStore(self.redis, settings.cache_ttl_seconds)
        self.workflow = None
        self.initialisation_error: str | None = None

    def initialise_rag(self):
        if self.workflow is not None:
            return self.workflow
        try:
            from bank_research_ai.embeddings.bedrock_embeddings import RetryingBedrockEmbeddings
            from bank_research_ai.generation.answer_generator import AnswerGenerator
            from bank_research_ai.generation.bedrock_chat import build_chat_model
            from bank_research_ai.graph.workflow import build_workflow
            from bank_research_ai.retrieval.retriever import FinanceRetriever
            from bank_research_ai.vectorstore.qdrant_store import build_store

            embeddings = RetryingBedrockEmbeddings(self.settings)
            store = build_store(self.settings, embeddings)
            retriever = FinanceRetriever(store, self.settings)
            generator = AnswerGenerator(build_chat_model(self.settings))
            self.workflow = build_workflow(retriever, generator)
            return self.workflow
        except Exception as exc:
            self.initialisation_error = f"{type(exc).__name__}: {exc}"
            raise RuntimeError(
                "RAG runtime is unavailable. Check Bedrock model IDs, AWS credentials, and Qdrant. "
                f"Cause: {self.initialisation_error}"
            ) from exc


@lru_cache
def get_runtime() -> Runtime:
    return Runtime(get_settings())
