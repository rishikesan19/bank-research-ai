from types import SimpleNamespace

from bank_research_ai.config import Settings
from bank_research_ai.generation import bedrock_chat


def test_bedrock_connectivity_with_mocked_model(monkeypatch):
    fake = SimpleNamespace(invoke=lambda prompt: SimpleNamespace(content="connected"))
    monkeypatch.setattr(bedrock_chat, "build_chat_model", lambda settings: fake)
    result = bedrock_chat.check_connectivity(
        Settings(bedrock_chat_model_id="mock", bedrock_embedding_model_id="mock")
    )
    assert result == {"ok": True, "model_id": "mock", "response": "connected"}
