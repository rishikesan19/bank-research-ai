"""Chat and session endpoints."""

import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from bank_research_ai.api.dependencies import Runtime, get_runtime, require_api_key
from bank_research_ai.api.schemas import ChatRequest, ChatResponse
from bank_research_ai.cache.answer_cache import build_cache_key, collection_version
from bank_research_ai.models import QuestionType

router = APIRouter(prefix="/api/v1", tags=["chat"], dependencies=[Depends(require_api_key)])
RuntimeDependency = Annotated[Runtime, Depends(get_runtime)]


def _chat(request: ChatRequest, runtime: Runtime) -> ChatResponse:
    points_count = None
    try:
        from bank_research_ai.vectorstore.collections import collection_status

        status = collection_status(runtime.settings)
        points_count = status.get("points_count")
    except Exception:
        pass
    dataset_version = collection_version(
        runtime.settings.metadata_dir / "documents.jsonl", points_count
    )
    key = build_cache_key(
        question=request.question,
        companies=request.companies,
        years=request.years,
        retrieval_config={
            "top_k": runtime.settings.top_k,
            "final_context_chunks": runtime.settings.final_context_chunks,
        },
        model_id=runtime.settings.bedrock_chat_model_id,
        prompt_version=runtime.settings.prompt_version,
        collection_version=dataset_version,
    )
    cached = runtime.answer_cache.get(key)
    if cached:
        cached["cached"] = True
        return ChatResponse.model_validate(cached)
    try:
        workflow = runtime.initialise_rag()
        state = workflow.invoke(
            {
                "question": request.question,
                "session_id": request.session_id or str(uuid.uuid4()),
                "selected_companies": request.companies,
                "selected_years": request.years,
                "retry_count": 0,
                "warnings": [],
            }
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503, detail="RAG service is temporarily unavailable"
        ) from exc
    response = ChatResponse(
        answer=state["generated_answer"],
        question_type=QuestionType(state["question_type"]),
        citations=state.get("citations", []),
        calculation=state.get("calculation_result"),
        confidence=state.get("confidence", 0),
        warnings=state.get("warnings", []),
        retrieval_time_ms=state.get("retrieval_time_ms", 0),
        generation_time_ms=state.get("generation_time_ms", 0),
        evidence=state.get("retrieved_chunks", []) if request.include_evidence else [],
    )
    runtime.answer_cache.put(key, response.model_dump(mode="json"))
    if request.session_id:
        runtime.sessions.append(
            request.session_id,
            {"question": request.question, "answer": response.answer},
        )
    return response


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, runtime: RuntimeDependency):
    return _chat(request, runtime)


@router.post("/chat/stream")
def chat_stream(request: ChatRequest, runtime: RuntimeDependency):
    response = _chat(request, runtime)

    def events():
        yield f"data: {json.dumps(response.model_dump(mode='json'))}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get("/sessions/{session_id}")
def get_session(session_id: str, runtime: RuntimeDependency):
    return {"session_id": session_id, "messages": runtime.sessions.get(session_id)}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str, runtime: RuntimeDependency):
    return {"deleted": runtime.sessions.delete(session_id)}
