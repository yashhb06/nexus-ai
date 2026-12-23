# Build context: repository root
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app:/app/backend
WORKDIR /app

COPY mcp_server/requirements.txt mcp_server/requirements.txt
RUN pip install --no-cache-dir -r mcp_server/requirements.txt

# Only the shared table definitions, not the agent or API code.
COPY backend/app/db backend/app/db
COPY backend/app/core/config.py backend/app/core/config.py
COPY mcp_server mcp_server

RUN useradd --system --uid 10001 nexus
USER nexus
EXPOSE 8001
CMD ["python", "-m", "mcp_server.server"]
