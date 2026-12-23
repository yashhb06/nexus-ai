"""Environment-based configuration. No secret has a usable default."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
EMBEDDING_DIMENSIONS = 384  # fixed by the pgvector column type; changing it needs a migration


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", extra="ignore", env_ignore_empty=True
    )

    environment: Literal["development", "test", "production"] = "development"

    # Database (role: nexus_app, which has no rights on leave/asset/ticket tables)
    database_url: str
    db_pool_size: int = 5
    db_statement_timeout_ms: int = 10_000

    # Authentication
    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(30, ge=1, le=240)
    cookie_secure: bool = False

    # MCP
    mcp_server_url: str = "http://127.0.0.1:8001/mcp"
    mcp_signing_key: str = Field(min_length=32)
    mcp_timeout_seconds: float = 15

    # LLM
    llm_provider: Literal["anthropic", "mock"] = "anthropic"
    llm_model: str = "claude-opus-5-6"
    llm_router_model: str | None = None  # optional cheaper model for classification
    llm_timeout_seconds: float = 60
    anthropic_api_key: str | None = None

    # Embeddings / RAG
    embedding_provider: Literal["fastembed", "hash"] = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: str | None = None
    chunk_size_tokens: int = Field(700, ge=100, le=2000)
    chunk_overlap_tokens: int = Field(100, ge=0, le=500)
    retrieval_top_k: int = Field(5, ge=1, le=20)
    retrieval_min_similarity: float | None = None  # None: the embedding provider's default
    retrieval_min_coverage: float = 0.42
    knowledge_base_dir: Path = REPO_ROOT / "knowledge_base"

    # Agent limits
    max_input_chars: int = 2000
    history_messages: int = 8
    max_tool_calls: int = 5
    max_tool_rounds: int = 3
    agent_timeout_seconds: float = 150
    pending_action_ttl_minutes: int = 30

    # HTTP
    cors_origins: str = "http://localhost:3000"
    max_body_bytes: int = 32_768
    chat_rate_limit_per_minute: int = 20
    login_rate_limit_per_minute: int = 10
    api_rate_limit_per_minute: int = 240

    # Shared mailboxes that are not personal data and may appear in answers
    pii_allowlist: str = (
        "hr@nexus-demo.example,it-support@nexus-demo.example,security@nexus-demo.example"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def pii_allowlist_set(self) -> frozenset[str]:
        return frozenset(v.strip().lower() for v in self.pii_allowlist.split(",") if v.strip())

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        if self.chunk_overlap_tokens >= self.chunk_size_tokens:
            raise ValueError("CHUNK_OVERLAP_TOKENS must be smaller than CHUNK_SIZE_TOKENS")
        if self.secret_key == self.mcp_signing_key:
            raise ValueError("SECRET_KEY and MCP_SIGNING_KEY must differ")
        if self.environment == "production":
            # Production must never quietly serve fake AI output.
            if self.llm_provider == "mock":
                raise ValueError("LLM_PROVIDER=mock is not allowed when ENVIRONMENT=production")
            if self.embedding_provider == "hash":
                raise ValueError("EMBEDDING_PROVIDER=hash is not allowed in production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true when ENVIRONMENT=production")
            if "*" in self.cors_origin_list:
                raise ValueError("Wildcard CORS is not allowed in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
