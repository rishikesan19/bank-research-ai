import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from bank_research_ai.api.dependencies import get_runtime
from bank_research_ai.api.main import app
from bank_research_ai.api.routes import health as health_routes
from bank_research_ai.config import Settings, get_settings

client = TestClient(app)
PRODUCTION_KEY = "test-production-api-key"


def production_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="production",
        api_key=PRODUCTION_KEY,
        aws_profile=None,
        bedrock_chat_model_id="test-chat-model",
        bedrock_embedding_model_id="test-embedding-model",
        cors_origins=["https://bankresearch.rishikesan.dev"],
    )


def test_health_is_public_with_generated_request_id():
    app.dependency_overrides[get_settings] = production_settings
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    uuid.UUID(response.headers["x-request-id"])


def test_ready_is_public(monkeypatch):
    runtime = SimpleNamespace(
        redis=SimpleNamespace(ping=lambda: True),
        settings=production_settings(),
    )
    qdrant = SimpleNamespace(get_collections=lambda: [])
    monkeypatch.setattr(health_routes, "qdrant_client", lambda settings: qdrant)
    app.dependency_overrides[get_runtime] = lambda: runtime
    try:
        response = client.get("/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_protected_endpoint_accepts_valid_api_key():
    app.dependency_overrides[get_settings] = production_settings
    try:
        response = client.get("/api/v1/companies", headers={"X-API-Key": PRODUCTION_KEY})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200


def test_protected_endpoint_rejects_missing_api_key():
    app.dependency_overrides[get_settings] = production_settings
    try:
        response = client.get("/api/v1/companies")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert response.json()["detail"] == "Missing or invalid API key"
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_protected_endpoint_rejects_invalid_api_key():
    app.dependency_overrides[get_settings] = production_settings
    try:
        response = client.get("/api/v1/companies", headers={"X-API-Key": "wrong"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401


def test_internal_error_response_is_safe():
    secret_value = "AWS_SECRET_ACCESS_KEY=must-not-leak"

    def fail_ping():
        raise RuntimeError(secret_value)

    runtime = SimpleNamespace(redis=SimpleNamespace(ping=fail_ping))
    app.dependency_overrides[get_runtime] = lambda: runtime
    try:
        response = client.get("/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert secret_value not in response.text
