import httpx
import pytest
from pydantic import ValidationError

from bank_research_ai.config import Settings
from bank_research_ai.frontend_client import APIConfigurationError, protected_request


def test_production_settings_require_api_key():
    with pytest.raises(ValidationError, match="API_KEY"):
        Settings(
            _env_file=None,
            app_env="production",
            api_key=None,
            aws_profile=None,
            bedrock_chat_model_id="chat-model",
            bedrock_embedding_model_id="embedding-model",
            cors_origins=["https://bankresearch.rishikesan.dev"],
        )


def test_production_settings_reject_wildcard_cors():
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        Settings(
            _env_file=None,
            app_env="production",
            api_key="test-key",
            aws_profile=None,
            bedrock_chat_model_id="chat-model",
            bedrock_embedding_model_id="embedding-model",
            cors_origins=["*"],
        )


def test_streamlit_client_sends_api_key(monkeypatch):
    captured = {}

    def fake_request(method, url, **kwargs):
        captured.update(method=method, url=url, **kwargs)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("API_KEY", "frontend-test-key")
    monkeypatch.setattr(httpx, "request", fake_request)

    response = protected_request("GET", "http://api:8000/api/v1/companies", timeout=5)

    assert response.status_code == 200
    assert captured["headers"]["X-API-Key"] == "frontend-test-key"


def test_streamlit_client_reports_missing_production_key(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("API_KEY", raising=False)

    with pytest.raises(APIConfigurationError, match="API_KEY"):
        protected_request("GET", "http://api:8000/api/v1/companies")
