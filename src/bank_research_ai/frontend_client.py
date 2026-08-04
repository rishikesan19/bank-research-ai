"""Small authenticated HTTP helper used by the Streamlit frontend."""

import os
from typing import Any

import httpx


class APIConfigurationError(RuntimeError):
    """Raised when production frontend authentication is not configured."""


def protected_request(method: str, url: str, **kwargs: Any) -> httpx.Response:
    api_key = os.getenv("API_KEY", "").strip()
    if not api_key and os.getenv("APP_ENV", "development").lower() == "production":
        raise APIConfigurationError("API_KEY is required for the production frontend")

    headers = dict(kwargs.pop("headers", {}))
    if api_key:
        headers["X-API-Key"] = api_key
    return httpx.request(method, url, headers=headers, **kwargs)
