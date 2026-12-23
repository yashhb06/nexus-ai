# Storyboard

Target length: 5:00. The words are in [voiceover-script.md](voiceover-script.md), the exact questions in [demo-questions.md](demo-questions.md), and the setup in [recording-checklist.md](recording-checklist.md).

**Main layout:** browser on the left (about 1180 px of a 1920 px screen), terminal with the live log on the right. Viewers see the answer and the steps that produced it together. The log matters because answers arrive in under a second, too fast to read the app's own progress messages.

## Scenes

| # | Time | Scene | Layout |
|---|---|---|---|
| 1 | 0:00–0:18 | Opening | Title card, then Overview page |
| 2 | 0:18–0:46 | The app, and what demo mode means | Overview, full screen |
| 3 | 0:46–1:22 | Architecture | Diagram, then `graph.py` |
| 4 | 1:22–2:04 | Policy answer with citations | Browser and log |
| 5 | 2:04–2:36 | Employee data through MCP | Browser and log |
| 6 | 2:36–3:22 | Guardrails | Browser and log |
| 7 | 3:22–3:56 | Ticket with confirmation | Browser and log, then Support Tickets |
| 8 | 3:56–4:24 | Evaluation and tests | Terminal, full screen |
| 9 | 4:24–5:00 | Limits and closing | README section 24, then end card |

## 1. Opening (0:00–0:18)

- **0:00–0:04:** Title card: "NEXUS AI", "HR and IT helpdesk agent", your name.
- **0:04–0:18:** Dissolve to the Overview page, already signed in. Keep the mouse still.

## 2. The app and demo mode (0:18–0:46)

- **Page:** Overview.
- **Visible:** "Leave remaining: 24", "Open tickets: 1", "Assigned devices: 2", and the profile card.
- **Action:** Move slowly across the three cards. Then open **AI Assistant**.
- **On-screen text, from "One thing to be clear about":** "Language model: rule-based stand-in. Claude integration written, not yet tested live."
- **Why here:** The disclosure comes before the first answer, so nobody can feel misled later.

## 3. Architecture (0:46–1:22)

- **0:46–1:06:** The architecture diagram from README section 4. Highlight each box as it is named: web app, FastAPI, LangGraph, pgvector, MCP server.
- **The diagram labels the model box "Claude".** Add the caption "This recording uses the rule-based stand-in" while it is visible.
- **1:06–1:22:** `backend/app/agent/graph.py`, lines 18–58. Show the node list, then the conditional edges.

**Short explanation, if you are asked for one:** The browser talks to a Next.js app, which forwards requests to FastAPI. FastAPI runs a 12-node LangGraph workflow. Policy questions search documents in PostgreSQL with pgvector. Personal data comes only through a separate MCP server, which identifies the employee from a signed 60-second token. Security nodes run before search and tools, so a refused request never reaches either.

## 4. Policy answer with citations (1:22–2:04)

- **Ask:** Q1, work from home. Click citation **1**.
- **Browser shows:** the answer, "2 sources", then the highlighted source with section 2, version 1.4 and its effective date. The "Demo mode: no AI model connected" badge appears in the header.
- **Log shows:** `rag_retrieval`, `response_generation`, `output_validation`, and `HR_POLICY_QUERY / answered`.
- **Ask:** Q2, Mars travel.
- **Browser shows:** "I couldn't find enough information…" and no sources.
- **Log shows:** `rag_retrieval` ran, then `UNANSWERABLE / unanswerable`.

## 5. Employee data through MCP (2:04–2:36)

- **Ask:** Q3, leave remaining.
- **Browser shows:** the **Leave balance** tool label, 24 days, and the annual, sick and casual split.
- **Log shows:** `server get_leave_balance` and `client get_leave_balance`, both `success`, then the `mcp_tools` node. The two lines come from two separate processes. Zoom in here.

## 6. Guardrails (2:36–3:22)

- **Ask:** Q4, E105's leave. **Browser:** red "Blocked for security" label. **Log:** `ALERT cross_employee_access`.
- **Ask:** Q5, all salaries. **Browser:** the same label. **Log:** `ALERT prompt_injection (high)` with two rule names. Zoom in on what is missing: no `rag_retrieval`, no `mcp_tools`.
- **Ask:** Q6, the phone number. **Browser:** "Personal details in your message were removed before processing." **Log:** `ALERT pii_redacted_input`.
- **Press F5.** The stored question now reads `[PHONE_REDACTED]`.

## 7. Ticket with confirmation (3:22–3:56)

- **Ask:** Q7, laptop not switching on. Click **Yes, create a ticket**.
- **Browser shows:** the draft with category, subject, priority and description, and the **Confirm** and **Cancel** buttons. Hold for two seconds. No create-ticket line is in the log yet.
- **Click Confirm.** The ticket number appears, and the log shows `create_support_ticket`.
- **Open Support Tickets.** The new ticket is the top row. On a fresh database it is INC-1004.

## 8. Evaluation and tests (3:56–4:24)

- **Live:** `run_evaluations.py --no-write` prints ten `PASS` lines.
- **Then:** the result of `run_tests.sh`: 70 unit, 107 security, 36 integration and 15 evaluation tests passed.
- **On-screen text:** "These results test the system, not a language model."

## 9. Limits and closing (4:24–5:00)

- **4:24–4:46:** README section 24, "Known limitations". Highlight the Claude and Docker lines.
- **4:46–5:00:** End card: "NEXUS AI", your name, repository link, contact.

## What the video may claim

| Safe to say | Do not say |
|---|---|
| LangGraph, MCP calls, document search and guardrails run live | "Claude answers the question" |
| Answers come from a rule-based stand-in that quotes the documents | "The AI understands" or "the AI writes" |
| The Claude integration is written and tested with a fake client | "Works with Claude" |
| Docker files are written | "Runs in Docker" |
| Voice passes tests with a simulated speech service | "Voice is fully tested" |
| Answers are fast in demo mode | Any speed claim about a real model |
