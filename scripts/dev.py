"""Run all of NEXUS AI without Docker: PostgreSQL, MCP server, backend and web app.

    python scripts/dev.py                 # Claude if ANTHROPIC_API_KEY is set, otherwise mock
    python scripts/dev.py --llm mock      # keyword rules, no API calls
    python scripts/dev.py --llm anthropic # let the SDK find credentials, e.g. `ant auth login`

Uses its own database in .dev-data/postgres, not the one in .env. Stop with Ctrl+C.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

import _paths
import setup_env
from dotenv import dotenv_values
from embedded_postgres import start
from sqlalchemy import create_engine, make_url, text

ROOT = _paths.ROOT
FRONTEND = ROOT / "frontend"
ROLE_URLS = ("DATABASE_URL", "MCP_DATABASE_URL", "MCP_WRITE_DATABASE_URL")


def build_environment(llm: str | None) -> dict[str, str]:
    setup_env.main()
    config = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    env = {**config, **os.environ, "PYTHONUTF8": "1"}
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT), str(ROOT / "backend")])

    server = make_url(start(ROOT / ".dev-data" / "postgres"))
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        if not connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = 'nexus'")):
            connection.execute(text("CREATE DATABASE nexus"))
    admin.dispose()
    # The embedded server picks a new port each start, so only names and passwords come from .env.
    database = server.set(database="nexus")
    env["ADMIN_DATABASE_URL"] = database.render_as_string(hide_password=False)
    for name in ROLE_URLS:
        role = make_url(config[name])
        url = database.set(username=role.username, password=role.password)
        env[name] = url.render_as_string(hide_password=False)

    env["LLM_PROVIDER"] = llm or ("anthropic" if env.get("ANTHROPIC_API_KEY") else "mock")
    if env["LLM_PROVIDER"] == "mock":
        print(
            "\n*** No AI model is connected (LLM_PROVIDER=mock). ***\n"
            "Answers come from keyword rules and quoted passages, and the app says so.\n"
            "Set ANTHROPIC_API_KEY in .env to use Claude.\n"
        )
    return env


def wait_for(url: str, process: subprocess.Popen, seconds: int = 120) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit(f"A service stopped before {url} was ready; see its output above.")
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(0.5)
    raise SystemExit(f"{url} was not ready after {seconds} seconds.")


def stop(processes: list[subprocess.Popen]) -> None:
    for process in reversed(processes):
        if process.poll() is not None:
            continue
        if os.name == "nt":  # npm starts child processes that terminate() would leave running
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False
            )
        else:
            process.terminate()
    for process in processes:
        process.wait(timeout=15)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--llm", choices=["anthropic", "mock"])
    parser.add_argument("--no-frontend", action="store_true", help="start only the API and MCP")
    parser.add_argument("--built", action="store_true", help="serve the production web build")
    args = parser.parse_args()

    sys.stdout.reconfigure(line_buffering=True)  # keep our messages in order with the services
    env = build_environment(args.llm)
    python = sys.executable
    for script in ("bootstrap_database", "seed_database", "ingest_documents"):
        subprocess.run([python, str(ROOT / "scripts" / f"{script}.py")], env=env, check=True)

    processes: list[subprocess.Popen] = []
    try:
        mcp = subprocess.Popen([python, "-m", "mcp_server.server"], env=env, cwd=ROOT)
        processes.append(mcp)
        wait_for("http://127.0.0.1:8001/health", mcp)
        backend = subprocess.Popen(
            [python, "-m", "uvicorn", "--factory", "app.main:create_app", "--port", "8000"],
            env=env,
            cwd=ROOT,
        )
        processes.append(backend)
        wait_for("http://127.0.0.1:8000/ready", backend)
        if not args.no_frontend:
            npm = shutil.which("npm")
            if npm is None:
                raise SystemExit("npm was not found. Install Node.js 22, or use --no-frontend.")
            command = "start" if args.built else "dev"
            # Without `env`: the web app needs none of the secrets.
            web = subprocess.Popen([npm, "run", command], cwd=FRONTEND)
            processes.append(web)
            wait_for("http://localhost:3000/login", web)
            print("\nNEXUS AI is ready: http://localhost:3000 (sign in as E102)")
        print("API documentation: http://127.0.0.1:8000/docs\nPress Ctrl+C to stop.", flush=True)
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        raise SystemExit("A service stopped; shutting down the others.")
    except KeyboardInterrupt:
        print("Stopping.")
    finally:
        stop(processes)


if __name__ == "__main__":
    main()
