# API

Base path `/api/v1`. Full schemas: <http://127.0.0.1:8000/docs>.

Sign-in sets an HttpOnly cookie. API clients can instead send the returned token as `Authorization: Bearer <token>`.

| Method and path | Purpose |
|---|---|
| `POST /auth/login` | Sign in with `employee_id` and `password` |
| `POST /auth/logout` | Clear the session cookie |
| `GET /auth/me` | The signed-in employee |
| `POST /chat` | Ask a question, get one JSON reply |
| `POST /chat/stream` | The same, with progress events |
| `GET /chat/history` | A conversation; the latest one if `conversation_id` is omitted |
| `DELETE /chat/history` | Delete one conversation, or all if `conversation_id` is omitted |
| `GET /employee/me`, `/employee/leave`, `/employee/assets` | Own profile, leave and devices |
| `GET /tickets`, `GET /tickets/{id}` | Own tickets |
| `POST /tickets` | Create a ticket; `confirmed: true` is required |
| `GET /knowledge/documents`, `/knowledge/health` | Indexed policies and index state |
| `GET /admin/security-events`, `/admin/audit-logs` | Administrators only |

Outside the base path, `GET /health` says the process is running and `GET /ready` checks the database and MCP server.

## Example

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"employee_id": "E102", "password": "<DEMO_PASSWORD>"}'

curl -s -X POST http://127.0.0.1:8000/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"message": "How many leave days do I have remaining?"}'
```

`message` is required (up to 2,000 characters). `conversation_id` continues a conversation. `channel` is `text` or `voice` and doesn't change how the message is handled.

## Stream events

Each line starts with `data: ` and holds one JSON object.

| `type` | Contents |
|---|---|
| `step` | `step`: the workflow node that started |
| `tool` | `tool`, and `status`: `running`, `success` or `error` |
| `message` | `message`: the finished reply, identical to `POST /chat` |
| `error` | `message`: text that is safe to show |

A reply's `outcome` is one of `answered`, `greeting`, `blocked`, `unauthorized`, `out_of_scope`, `unanswerable`, `ticket_details_needed`, `ticket_confirmation`, `ticket_created`, `ticket_cancelled` or `error`. `is_mock` is true when no real language model was used.

## Errors

```json
{ "error": { "code": "not_authenticated", "message": "Please sign in to continue.", "request_id": "…" } }
```

| Status | Meaning |
|---|---|
| 401 | Not signed in, or the session ended |
| 403 | Not allowed |
| 409 | Ticket not confirmed |
| 413 | Request too large |
| 422 | A field is not valid |
| 429 | Too many requests |
| 503 | Database or MCP server unavailable |
