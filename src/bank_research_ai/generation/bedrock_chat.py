"""Amazon Bedrock chat model construction and friendly connectivity diagnostics."""

from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from langchain_aws import ChatBedrockConverse

from bank_research_ai.config import Settings
from bank_research_ai.embeddings.bedrock_embeddings import humanise_bedrock_error


def build_chat_model(settings: Settings) -> ChatBedrockConverse:
    if not settings.bedrock_chat_model_id:
        raise RuntimeError("BEDROCK_CHAT_MODEL_ID is not configured")
    return ChatBedrockConverse(
        model_id=settings.bedrock_chat_model_id,
        region_name=settings.aws_region,
        credentials_profile_name=settings.aws_profile or None,
        temperature=settings.bedrock_temperature,
        max_tokens=settings.bedrock_max_tokens,
    )


def check_connectivity(settings: Settings) -> dict:
    try:
        model = build_chat_model(settings)
        response = model.invoke("Reply with exactly: connected")
        return {
            "ok": True,
            "model_id": settings.bedrock_chat_model_id,
            "response": response.content,
        }
    except (BotoCoreError, ClientError, NoCredentialsError, RuntimeError) as exc:
        return {"ok": False, "error": humanise_bedrock_error(exc)}
