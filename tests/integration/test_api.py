from fastapi.testclient import TestClient

from bank_research_ai.api.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "x-request-id" in response.headers


def test_chat_schema_rejects_invalid_company():
    response = client.post(
        "/api/v1/chat",
        json={"question": "What was profit?", "companies": ["unknown"], "years": [2025]},
    )
    assert response.status_code == 422


def test_catalogue_endpoints():
    assert client.get("/api/v1/companies").status_code == 200
    assert client.get("/api/v1/years").json() == [2023, 2024, 2025]
