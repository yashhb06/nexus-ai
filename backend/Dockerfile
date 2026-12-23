# Build context: repository root
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app:/app/backend \
    EMBEDDING_CACHE_DIR=/opt/models
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Download the default embedding model now, so the container starts without internet access to it.
ARG EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
RUN python -c "import sys; from fastembed import TextEmbedding; TextEmbedding(sys.argv[1], cache_dir='/opt/models')" "$EMBEDDING_MODEL"

COPY backend backend
COPY scripts scripts
COPY knowledge_base knowledge_base

RUN useradd --system --uid 10001 nexus && chown -R nexus /opt/models
USER nexus
EXPOSE 8000
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
