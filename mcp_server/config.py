from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore", env_ignore_empty=True
    )

    mcp_database_url: str  # role nexus_mcp_reader: SELECT only
    mcp_write_database_url: str  # role nexus_mcp_writer: INSERT tickets and audit rows
    mcp_signing_key: str = Field(min_length=32)
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8001
    mcp_allowed_hosts: str = "127.0.0.1:*,localhost:*"


@lru_cache
def get_mcp_settings() -> MCPSettings:
    return MCPSettings()  # type: ignore[call-arg]
