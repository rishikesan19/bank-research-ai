"""BankResearch AI FastAPI entry point."""

import time
import uuid

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from bank_research_ai.api.routes import chat, documents, evaluation, health
from bank_research_ai.config import get_settings
from bank_research_ai.logging_config import configure_logging

settings = get_settings()
configure_logging(settings.log_level)
log = structlog.get_logger()

app = FastAPI(
    title="BankResearch AI",
    version="0.1.0",
    default_response_class=ORJSONResponse,
    description="Grounded RAG over five banks' annual reports.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        log.error(
            "unhandled_request_error",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            exception_type=type(exc).__name__,
        )
        response = ORJSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )
    duration_ms = (time.perf_counter() - started) * 1000
    response.headers["x-request-id"] = request_id
    response.headers["x-response-time-ms"] = f"{duration_ms:.2f}"
    log.info(
        "http_request",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=round(duration_ms, 2),
    )
    return response


def _error_body(request: Request, detail: str) -> dict[str, str]:
    body = {"detail": detail}
    request_id = getattr(request.state, "request_id", None)
    if request_id:
        body["request_id"] = request_id
    return body


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=exc.status_code,
        content=_error_body(request, str(exc.detail)),
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> ORJSONResponse:
    del exc
    return ORJSONResponse(
        status_code=422,
        content=_error_body(request, "Request validation failed"),
    )


app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(evaluation.router)
