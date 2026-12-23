import pytest
from app.core.config import Settings
from pydantic import ValidationError

BASE = {
    "database_url": "postgresql+psycopg://u:p@h/d",
    "secret_key": "a" * 32,
    "mcp_signing_key": "b" * 32,
}


def build(**overrides) -> Settings:
    return Settings(_env_file=None, **{**BASE, **overrides})


def production(**overrides) -> Settings:
    return build(**{"environment": "production", "cookie_secure": True, **overrides})


def test_production_accepts_real_providers():
    assert production().llm_provider == "anthropic"


@pytest.mark.parametrize(
    "bad",
    [
        {"llm_provider": "mock"},
        {"embedding_provider": "hash"},
        {"cookie_secure": False},
        {"cors_origins": "*"},
    ],
)
def test_production_refuses_unsafe_settings(bad):
    with pytest.raises(ValidationError):
        production(**bad)


@pytest.mark.parametrize(
    "bad",
    [
        {"secret_key": "short"},
        {"mcp_signing_key": "a" * 32},
        {"chunk_size_tokens": 100, "chunk_overlap_tokens": 100},
    ],
)
def test_rejects_invalid_settings(bad):
    with pytest.raises(ValidationError):
        build(**bad)
