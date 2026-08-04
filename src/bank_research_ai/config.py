"""Validated application configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_env: str = "development"
    log_level: str = "INFO"
    api_base_url: str = "http://localhost:8000"
    api_key: str | None = None
    aws_region: str = "eu-west-2"
    aws_profile: str | None = "finance-rag"
    bedrock_chat_model_id: str = ""
    bedrock_embedding_model_id: str = ""
    parser_backend: str = "local"
    docling_batch_pages: int = Field(5, ge=1, le=100)
    docling_batch_timeout_seconds: int = Field(1800, ge=60)
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "bank_annual_reports"
    redis_url: str = "redis://localhost:6379/0"
    top_k: int = Field(12, ge=1, le=100)
    final_context_chunks: int = Field(6, ge=1, le=30)
    chunk_size_tokens: int = Field(700, ge=100)
    chunk_overlap_tokens: int = Field(100, ge=0)
    cache_ttl_seconds: int = Field(3600, ge=0)
    bedrock_max_tokens: int = Field(1500, ge=1)
    bedrock_temperature: float = Field(0.1, ge=0, le=1)
    min_retrieval_score: float = Field(0.35, ge=0, le=1)
    enable_reranking: bool = False
    enable_streaming: bool = True
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8501"])
    max_upload_size_mb: int = 100
    data_dir: Path = Path("data")
    prompt_version: str = "v1"

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        if self.app_env.lower() != "production":
            return self

        missing = [
            name
            for name, value in (
                ("API_KEY", self.api_key),
                ("BEDROCK_CHAT_MODEL_ID", self.bedrock_chat_model_id),
                ("BEDROCK_EMBEDDING_MODEL_ID", self.bedrock_embedding_model_id),
            )
            if not value or not str(value).strip()
        ]
        if missing:
            raise ValueError(f"Missing required production settings: {', '.join(missing)}")
        if "*" in self.cors_origins:
            raise ValueError("CORS_ORIGINS must not contain '*' in production")
        return self

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def metadata_dir(self) -> Path:
        return self.data_dir / "metadata"

    @property
    def parsed_dir(self) -> Path:
        return self.data_dir / "parsed"

    def require_bedrock(self) -> None:
        missing = [
            name
            for name, value in (
                ("BEDROCK_CHAT_MODEL_ID", self.bedrock_chat_model_id),
                ("BEDROCK_EMBEDDING_MODEL_ID", self.bedrock_embedding_model_id),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(f"Missing required Bedrock configuration: {', '.join(missing)}")


@lru_cache
def get_settings() -> Settings:
    return Settings()
