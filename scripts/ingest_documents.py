"""Ingest knowledge_base/ into pgvector. Safe to run repeatedly; unchanged files are skipped."""

import argparse
import os

import _paths
from app.core.config import get_settings
from app.rag.embeddings import build_embedding_provider
from app.rag.ingestion import Ingestor
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prune", action="store_true", help="also delete documents whose file no longer exists"
    )
    args = parser.parse_args()
    load_dotenv(_paths.ROOT / ".env")
    settings = get_settings()
    ingestor = Ingestor(
        build_embedding_provider(settings),
        settings.chunk_size_tokens,
        settings.chunk_overlap_tokens,
    )
    # The app role can only read knowledge tables, so ingestion uses the owner role.
    engine = create_engine(os.environ["ADMIN_DATABASE_URL"])
    with Session(engine) as session, session.begin():
        report = ingestor.ingest_directory(session, settings.knowledge_base_dir, prune=args.prune)
    engine.dispose()
    print(
        f"Added {len(report.added)}, updated {len(report.updated)}, "
        f"unchanged {len(report.unchanged)}, removed {len(report.removed)}"
    )
    for name, reason in report.failed.items():
        print(f"FAILED {name}: {reason}")
    if report.failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
