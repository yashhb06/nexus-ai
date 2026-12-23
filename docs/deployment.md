# Deployment

The Compose setup is meant for one machine and a demonstration. **It has not been built yet**, because Docker wasn't available during development. Expect to check the first run.

## Start

```bash
python scripts/setup_env.py
docker compose up --build
```

`setup_env.py` needs only Python itself, and never overwrites an existing `.env`.

| Service | Reachable from | Healthy when |
|---|---|---|
| `postgres` | Other containers | It accepts connections |
| `migrate` | (runs once) | It exits successfully |
| `mcp` | Other containers | It can query the database |
| `backend` | `127.0.0.1:8000` | The database and MCP server respond |
| `frontend` | `127.0.0.1:3000` | The sign-in page loads |

## Common tasks

```bash
docker compose logs -f backend
docker compose run --rm migrate python scripts/ingest_documents.py
docker compose run --rm migrate python scripts/run_evaluations.py --base-url http://backend:8000 --no-write
docker compose down        # stop, keep data
docker compose down -v     # stop and delete all data
```

To add a policy, put the file in `knowledge_base/hr` or `knowledge_base/it` with the same header fields as the existing files, then rebuild.

The database password is set when the volume is first created. Changing `POSTGRES_PASSWORD` later has no effect until the volume is recreated or the password is changed in PostgreSQL. The other three role passwords are updated by `migrate` on every start.

## Production

Set `ENVIRONMENT=production` and `COOKIE_SECURE=true`, use Claude, and put an HTTPS proxy in front of port 3000. The backend refuses to start with mock AI, insecure cookies or wildcard CORS.

- The proxy must not buffer `/api/v1/chat/stream`, and should allow responses of up to 180 seconds.
- `BACKEND_URL` is fixed when the web image is built. Rebuild to change it.
- Run one backend process, or move rate limits to shared storage first.
- Use a managed PostgreSQL 16+ with pgvector and backups.
- Don't run `seed_database.py`; it creates demo employees.

[security.md](security.md) lists what else is needed before real employee data is used.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Compose reports a missing variable | `.env` doesn't exist; run `setup_env.py` |
| The assistant returns errors but the dashboard works | `ANTHROPIC_API_KEY` is missing or invalid |
| "Demo mode" badge | `LLM_PROVIDER=mock` |
| Knowledge Base shows "Needs re-indexing" | The embedding model changed; run the ingestion script |
| No microphone button | The browser has no speech recognition; use Chrome or Edge |
