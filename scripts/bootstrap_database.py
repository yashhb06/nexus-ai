"""Migrate the schema and create the three least-privilege roles. Safe to run repeatedly.

Needs ADMIN_DATABASE_URL (schema owner). Role names and passwords are read from
DATABASE_URL, MCP_DATABASE_URL and MCP_WRITE_DATABASE_URL.
"""

import _paths
from alembic import command
from alembic.config import Config
from psycopg import sql
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, make_url

APP_GRANTS = """
GRANT SELECT ON employees, departments, knowledge_documents, knowledge_chunks,
    security_events, audit_logs TO {role};
GRANT SELECT, INSERT, UPDATE, DELETE ON chat_conversations, chat_messages TO {role};
GRANT INSERT ON security_events, audit_logs TO {role};
GRANT USAGE ON SEQUENCE chat_messages_id_seq, security_events_id_seq, audit_logs_id_seq TO {role};
"""
READER_GRANTS = """
GRANT SELECT (id, full_name, email, job_title, location, hire_date, role, is_active,
    department_id, manager_id, created_at, updated_at) ON employees TO {role};
GRANT SELECT ON departments, leave_balances, leave_transactions, company_holidays,
    employee_assets, support_tickets TO {role};
"""
WRITER_GRANTS = """
GRANT SELECT (id, is_active) ON employees TO {role};
GRANT SELECT, INSERT ON support_tickets TO {role};
GRANT INSERT ON audit_logs TO {role};
GRANT SELECT (id, created_at) ON audit_logs TO {role};
GRANT USAGE ON SEQUENCE audit_logs_id_seq TO {role};
"""


class BootstrapSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_paths.ROOT / ".env", extra="ignore")

    admin_database_url: str
    database_url: str
    mcp_database_url: str
    mcp_write_database_url: str


def bootstrap(settings: BootstrapSettings) -> None:
    config = Config(str(_paths.ROOT / "backend" / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", settings.admin_database_url.replace("%", "%%"))
    command.upgrade(config, "head")

    engine = create_engine(settings.admin_database_url)
    with engine.begin() as connection:
        raw = connection.connection.driver_connection
        # Two bootstraps of the same database must take turns.
        raw.execute("SELECT pg_advisory_xact_lock(727001)")
        for url, grants in (
            (settings.database_url, APP_GRANTS),
            (settings.mcp_database_url, READER_GRANTS),
            (settings.mcp_write_database_url, WRITER_GRANTS),
        ):
            _ensure_role(raw, url, grants)
    engine.dispose()


def _ensure_role(connection, url: str, grants: str) -> None:
    parsed = make_url(url)
    if not parsed.username or not parsed.password:
        raise ValueError("Role URLs need a username and password")
    role, password = sql.Identifier(parsed.username), sql.Literal(parsed.password)
    exists = connection.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s", (parsed.username,)
    ).fetchone()
    verb = "ALTER" if exists else "CREATE"
    connection.execute(
        sql.SQL(
            verb + " ROLE {role} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {password}"
        ).format(role=role, password=password)
    )
    connection.execute(
        sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {role}").format(role=role)
    )
    connection.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {role}").format(role=role))
    connection.execute(sql.SQL(grants).format(role=role))


if __name__ == "__main__":
    bootstrap(BootstrapSettings())  # type: ignore[call-arg]
    print("Schema is up to date; roles and grants applied.")
