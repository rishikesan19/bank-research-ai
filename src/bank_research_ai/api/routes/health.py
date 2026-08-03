"""Liveness/readiness and dependency status."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from bank_research_ai.api.dependencies import Runtime, get_runtime
from bank_research_ai.api.schemas import HealthResponse
from bank_research_ai.vectorstore.collections import qdrant_client

router = APIRouter(tags=["health"])
RuntimeDependency = Annotated[Runtime, Depends(get_runtime)]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=HealthResponse)
def ready(response: Response, runtime: RuntimeDependency) -> HealthResponse:
    dependencies = {"redis": runtime.redis.ping(), "qdrant": False, "bedrock_configured": False}
    try:
        qdrant_client(runtime.settings).get_collections()
        dependencies["qdrant"] = True
    except Exception:
        pass
    dependencies["bedrock_configured"] = bool(
        runtime.settings.bedrock_chat_model_id and runtime.settings.bedrock_embedding_model_id
    )
    ready_state = all(dependencies.values())
    if not ready_state:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="ready" if ready_state else "degraded", dependencies=dependencies)
