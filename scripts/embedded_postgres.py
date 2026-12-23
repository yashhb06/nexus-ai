"""PostgreSQL 16 with pgvector from a Python wheel, for development without Docker."""

import logging
from pathlib import Path

import pixeltable_pgserver


def start(data_dir: Path) -> str:
    """Start (or join) the server for this folder and return its SQLAlchemy URL.

    It stops when the last process using it exits.
    """
    logging.getLogger("pixeltable_pgserver").setLevel(logging.WARNING)
    data_dir.mkdir(parents=True, exist_ok=True)
    server = pixeltable_pgserver.get_server(data_dir, cleanup_mode="stop")
    return server.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
