# Architecture

## Processes

| Process | Port | Responsibility |
|---|---|---|
| Web app (Next.js) | 3000 | Interface; forwards `/api` to the backend so the browser sees one origin |
| Backend (FastAPI) | 8000 | Sign-in, agent, document search, chat history |
| MCP server | 8001 | The only route to leave, asset and ticket records |
| PostgreSQL + pgvector | 5432 | All data, with a separate role per job |

## One chat message

1. The browser posts the text to `/api/v1/chat/stream` with its session cookie.
2. The backend verifies the session, applies the rate limit and loads recent history.
3. The LangGraph workflow runs. Each node reports a `step` event, and each tool a `tool` event.
4. The validated answer is stored and sent as one `message` event.

## Workflow nodes

| Node | Purpose | May stop the request |
|---|---|---|
| `input_validation` | Length, empty and control-character checks | Yes |
| `injection_detection` | Pattern checks for attacks | Yes |
| `pii_input` | Removes personal data before the model or database sees it | |
| `scope_classification` | HR/IT or not, and a second opinion on attacks | Yes |
| `intent_classification` | Chooses policies, records, tickets or a mix | Yes |
| `rag_retrieval` | Finds policy passages | Yes, if nothing is strong enough |
| `mcp_tools` | Calls read-only employee tools | Yes |
| `ticket_workflow` | Collects details, asks for confirmation, creates the ticket | |
| `response_generation` | Writes an answer from the evidence | Yes |
| `output_validation` | Checks citations, figures, relevance and leaks | |
| `pii_redaction` | Final personal-data removal | |
| `final_response` | Assembles the reply | |

A stopped request goes straight to `pii_redaction` and `final_response`.

## Ticket confirmation

Drafts are stored on the server with the conversation and expire after 30 minutes. Confirming claims the draft atomically, so pressing Confirm twice can't create two tickets. Only then does the backend sign an MCP token that allows writing.

## Design decisions

| Decision | Reason | Cost |
|---|---|---|
| Employee data only through MCP, even for the dashboard | One place enforces access, backed by database permissions | An extra network call |
| Tools take no employee ID | Neither a user nor the model can ask for someone else | Managers can't look up their team |
| Answers are validated before anything is shown | An unsupported claim never appears on screen | No word-by-word streaming; progress is streamed instead |
| Word coverage as well as vector similarity | Similarity alone accepted plausible but wrong passages | Very short questions can be missed |
| Local embeddings | Documents stay in-house and need no key | A model download of roughly 100 MB |
| A labelled mock model | Repeatable tests with no cost | It says nothing about Claude's quality |

## Language model

`LLMProvider` is the interface; `AnthropicProvider` and `MockLLMProvider` implement it. The Anthropic provider uses structured outputs for classification and drafting, and turns on the API's server-side fallback, so a request declined by Opus 5.6's safety checks may be answered by another Claude model. Claude Opus 5.6 requires 30-day data retention. Set `LLM_MODEL` to change the model.

The mock is refused when `ENVIRONMENT=production`, and the web app shows a badge while it is in use.
