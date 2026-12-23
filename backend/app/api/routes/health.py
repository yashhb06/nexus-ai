import asyncio

import httpx2
from fastapi import APIRouter, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import ServicesDep

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """The process is running."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(response: Response, services: ServicesDep) -> dict[str, object]:
    """The process can serve requests: the database and MCP server both respond."""

    def database_ok() -> bool:
        try:
            with services.database.session() as session:
                session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return False
        return True

    async def mcp_ok() -> bool:
        url = httpx2.URL(services.settings.mcp_server_url).copy_with(path="/health")
        try:
            async with httpx2.AsyncClient(timeout=5) as client:
                return (await client.get(url)).status_code == 200
        except httpx2.HTTPError:
            return False

    database, mcp = await asyncio.gather(asyncio.to_thread(database_ok), mcp_ok())
    if not (database and mcp):
        response.status_code = 503
    return {
        "status": "ready" if database and mcp else "unavailable",
        "database": database,
        "mcp": mcp,
        "llm_provider": services.settings.llm_provider,
    }
