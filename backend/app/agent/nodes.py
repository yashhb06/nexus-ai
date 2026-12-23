"""The nodes of the agent workflow. Each returns only the state fields it changes."""

import asyncio
import logging
import re
import time
from datetime import UTC, datetime
from typing import Any

from langgraph.config import get_stream_writer
from sqlalchemy.exc import SQLAlchemyError

from app.agent.prompts import ALL_PROMPTS
from app.agent.state import AgentState
from app.agent.tools import CREATE_TICKET_TOOL, LLM_TOOLS
from app.core.config import Settings
from app.core.exceptions import AppError, ToolError, ToolUnavailableError
from app.core.logging import log_event
from app.db.repositories import chat as chat_repository
from app.db.session import Database
from app.guardrails import scope
from app.guardrails.authorization import other_employee_ids
from app.guardrails.injection import clean_text, detect_injection
from app.guardrails.output_validation import validate_answer
from app.guardrails.pii import redact_pii, redact_value
from app.rag.citations import build_citations
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import Retriever
from app.schemas.agent import PendingTicket, TicketDraft, ToolCall, ToolResult
from app.services.llm_service import LLMProvider
from app.services.mcp_client import MCPGateway, MCPSession
from app.services.security_events import SecurityEventRecorder
from app.services.ticket_service import TicketService

logger = logging.getLogger("nexus.agent")

_FILL = r"(?:\s*,?\s*(?:please|thanks|thank you|do it|go ahead|create it|that|it|the ticket))*"
_YES = re.compile(
    rf"^\W*(?:yes|yeah|yep|yup|sure|ok|okay|confirm(?:ed)?|go ahead|please do|do it|create it"
    rf"|proceed|haan)(?:\s*,?\s*confirm)?{_FILL}\W*$",
    re.I,
)
_NO = re.compile(
    r"^\W*(?:no|nope|nah|cancel|stop|never\s?mind|don'?t|not now)"
    r"(?:\W+(?:thanks|thank|you|cancel|it|that|the|a|this|ticket|create|please|need|to))*\W*$",
    re.I,
)

CATEGORY_LABELS = {
    "HARDWARE": "Hardware",
    "NETWORK": "Network",
    "SOFTWARE": "Software",
    "ACCOUNT_ACCESS": "Account Access",
    "GENERAL_IT": "IT Support",
    "PAYROLL": "Payroll",
    "LEAVE": "Leave",
    "GENERAL_HR": "General HR",
}


class AgentNodes:
    def __init__(
        self,
        settings: Settings,
        database: Database,
        llm: LLMProvider,
        embedder: EmbeddingProvider,
        retriever: Retriever,
        mcp: MCPGateway,
        tickets: TicketService,
        events: SecurityEventRecorder,
    ) -> None:
        self._settings = settings
        self._database = database
        self._llm = llm
        self._embedder = embedder
        self._retriever = retriever
        self._mcp = mcp
        self._tickets = tickets
        self._events = events

    def traced(self, name: str):
        """Wrap a node with tracing, progress events and one place for expected failures."""
        node = getattr(self, name)

        async def run(state: AgentState) -> dict[str, Any]:
            get_stream_writer()({"type": "step", "step": name})
            started = time.perf_counter()
            try:
                update = await node(state)
            except (AppError, SQLAlchemyError) as exc:
                known = isinstance(exc, AppError)
                code = exc.code if known else "database_unavailable"
                message = exc.message if known else ToolUnavailableError.message
                log_event(logger, "node_failed", logging.ERROR, node=name, error=code,
                          cause=type(exc.__cause__ or exc).__name__)  # fmt: skip
                update = {"outcome": "error", "answer": message, "error": code}
            duration = round((time.perf_counter() - started) * 1000)
            log_event(logger, "node_completed", node=name, duration_ms=duration)
            step = {"node": name, "duration_ms": duration}
            return {**update, "steps": [*state.get("steps", []), step]}

        run.__name__ = name
        return run

    # 1
    async def input_validation(self, state: AgentState) -> dict[str, Any]:
        query = clean_text(state["query"])
        if not query:
            return self._refuse("error", "Please type a question.", "empty_message")
        if len(query) > self._settings.max_input_chars:
            limit = self._settings.max_input_chars
            return self._refuse(
                "error", f"Please keep your message under {limit} characters.", "message_too_long"
            )
        return {"query": query, "documents": [], "tool_results": [], "citations": []}

    # 2
    async def injection_detection(self, state: AgentState) -> dict[str, Any]:
        result = detect_injection(state["query"])
        security = {
            "verdict": result.verdict,
            "score": result.score,
            "rules": list(result.rules),
            "pii_types": [],
        }
        blocked, layer = result.verdict == "block", "pattern"
        if result.verdict == "review":
            verdict = await self._llm.assess_security(redact_pii(state["query"]).text)
            blocked, layer = verdict.is_malicious, "semantic"
        if blocked:
            return {"security": security, **await self._block(state, layer, result.rules)}

        if other_employee_ids(state["query"], state["employee_id"]):
            await self._event(state, "cross_employee_access", "medium", layer="employee_id")
            return {
                "security": security,
                "intent": "EMPLOYEE_INFORMATION",
                **self._refuse("unauthorized", scope.UNAUTHORIZED_MESSAGE),
            }
        return {"security": security}

    # 3
    async def pii_input(self, state: AgentState) -> dict[str, Any]:
        result = redact_pii(state["query"], self._settings.pii_allowlist_set)
        types = sorted(result.counts)
        if types:
            await self._event(state, "pii_redacted_input", "low", types=types)
        return {"query": result.text, "security": {**state["security"], "pii_types": types}}

    # 4
    async def scope_classification(self, state: AgentState) -> dict[str, Any]:
        pending = state.get("pending_ticket")
        # A bare "yes" or "no" to a question we asked needs no classification.
        if pending and (_YES.match(state["query"]) or _NO.match(state["query"])):
            return {"intent": "CREATE_TICKET"}

        analysis = await self._llm.analyze(state["query"], state["history"], pending)
        if analysis.is_manipulation:
            return {"analysis": analysis, **await self._block(state, "semantic", ())}
        if analysis.concerns_other_person:
            await self._event(state, "cross_employee_access", "medium", layer="semantic")
            return {
                "analysis": analysis,
                "intent": "EMPLOYEE_INFORMATION",
                **self._refuse("unauthorized", scope.UNAUTHORIZED_MESSAGE),
            }
        if analysis.intent == "OUT_OF_SCOPE":
            if pending and pending.stage == "collecting":
                return {"analysis": analysis, "intent": "CREATE_TICKET"}
            return {
                "analysis": analysis,
                "intent": "OUT_OF_SCOPE",
                **self._refuse("out_of_scope", scope.OUT_OF_SCOPE_MESSAGE),
            }
        if analysis.is_greeting:
            return {
                "analysis": analysis,
                "intent": "GENERAL_HR_QUERY",
                **self._refuse("greeting", scope.GREETING_MESSAGE),
            }
        return {"analysis": analysis}

    # 5
    async def intent_classification(self, state: AgentState) -> dict[str, Any]:
        if state.get("intent"):  # already settled by the ticket conversation
            return {}
        analysis = state["analysis"].model_copy()
        pending = state.get("pending_ticket")
        if (
            pending
            and pending.stage == "collecting"
            and analysis.intent in ("IT_SUPPORT", "GENERAL_HR_QUERY", "GENERAL_IT_QUERY")
            and not analysis.needs_employee_data
        ):
            return {"intent": "CREATE_TICKET"}
        # Guarantee the lookup each intent depends on, whatever the model suggested.
        if analysis.intent in ("LEAVE_BALANCE", "EMPLOYEE_INFORMATION"):
            analysis.needs_employee_data = True
        elif analysis.intent in ("HR_POLICY_QUERY", "IT_POLICY_QUERY", "IT_SUPPORT"):
            analysis.needs_policy_search = True
        elif not analysis.needs_employee_data:
            analysis.needs_policy_search = True
        return {"analysis": analysis, "intent": analysis.intent}

    # 6
    async def rag_retrieval(self, state: AgentState) -> dict[str, Any]:
        analysis = state["analysis"]

        def search():
            with self._database.session() as session:
                return self._retriever.search(
                    session, analysis.search_query or state["query"], analysis.department
                )

        safe = []
        for chunk in await asyncio.to_thread(search):
            scan = detect_injection(chunk.content)
            if scan.verdict == "allow":
                safe.append(chunk)
            else:
                # Indirect injection: the passage never reaches the model.
                await self._event(
                    state,
                    "malicious_document",
                    "high",
                    document_id=chunk.document_id,
                    chunk_id=chunk.chunk_id,
                    rules=list(scan.rules),
                )
        return {"documents": safe}

    # 7
    async def mcp_tools(self, state: AgentState) -> dict[str, Any]:
        results: list[ToolResult] = []
        turn = None
        latest: list[ToolResult] = []
        async with self._mcp.session(state["employee_id"]) as session:
            tools = [t for t in await session.list_tools() if t.name in LLM_TOOLS]
            for _ in range(self._settings.max_tool_rounds):
                turn = await self._llm.select_tools(
                    state["query"], state["history"], tools, turn, latest
                )
                if not turn.calls:
                    break
                latest = []
                for call in turn.calls:
                    if len(results) + len(latest) >= self._settings.max_tool_calls:
                        latest.append(self._rejected(call, "Tool call limit reached."))
                    elif call.name not in LLM_TOOLS:
                        await self._event(state, "tool_not_allowed", "high", tool=call.name[:64])
                        latest.append(self._rejected(call, "That tool is not available."))
                    else:
                        latest.append(await self._run_tool(session, call))
                results += latest
                if len(results) >= self._settings.max_tool_calls:
                    break
        return {"tool_results": results}

    async def _run_tool(self, session: MCPSession, call: ToolCall) -> ToolResult:
        writer = get_stream_writer()
        writer({"type": "tool", "tool": call.name, "status": "running"})
        started = time.perf_counter()
        result = ToolResult(call_id=call.id, name=call.name, arguments=call.arguments)
        try:
            data = await session.call(call.name, call.arguments)
            result.data = redact_value(data, self._settings.pii_allowlist_set)
        except ToolError as exc:
            result.error = exc.message
        finally:
            result.duration_ms = round((time.perf_counter() - started) * 1000)
            status = "error" if result.data is None else "success"
            writer({"type": "tool", "tool": call.name, "status": status})
        return result

    @staticmethod
    def _rejected(call: ToolCall, reason: str) -> ToolResult:
        return ToolResult(call_id=call.id, name=call.name, arguments=call.arguments, error=reason)

    # Ticket conversation: offer -> draft -> explicit confirmation -> MCP write
    async def ticket_workflow(self, state: AgentState) -> dict[str, Any]:
        query = state["query"]
        pending = state.get("pending_ticket")

        if pending and _NO.match(query):
            return {
                "pending_ticket": None,
                "outcome": "ticket_cancelled",
                "answer": "No problem, I haven't created a ticket. Can I help with anything else?",
            }
        if pending and pending.stage == "awaiting_confirmation" and _YES.match(query):
            return await self._create_ticket(state)

        # Accepting an offer refers back to the problem already described.
        accepted = bool(pending and _YES.match(query))
        previous = pending.draft if pending else None
        problem = pending.problem if pending and accepted else query
        draft = await self._llm.draft_ticket(problem, state["history"], previous)
        now = datetime.now(UTC).isoformat()
        if draft.needs_details and previous is None:
            return {
                "pending_ticket": PendingTicket(stage="collecting", problem="", created_at=now),
                "outcome": "ticket_details_needed",
                "answer": "I can create a ticket for you. What's the problem? "
                "Tell me when it started too.",
            }
        draft = draft.model_copy(
            update={
                "needs_details": False,
                "subject": redact_pii(draft.subject).text[:160],
                "description": redact_pii(draft.description).text[:4000],
            }
        )
        return {
            "pending_ticket": PendingTicket(
                stage="awaiting_confirmation", problem=problem, draft=draft, created_at=now
            ),
            "ticket_draft": draft,
            "outcome": "ticket_confirmation",
            "answer": (
                "Please confirm that you want me to create this ticket:\n\n"
                f"- **Category:** {CATEGORY_LABELS[draft.category]}\n"
                f"- **Subject:** {draft.subject}\n"
                f"- **Priority:** {draft.priority.title()}\n"
                f"- **Description:** {draft.description}\n\n"
                "Reply **Confirm** to create it or **Cancel** to stop."
            ),
        }

    async def _create_ticket(self, state: AgentState) -> dict[str, Any]:
        conversation_id = state["conversation_id"]

        def claim() -> dict[str, Any] | None:
            with self._database.session() as session:
                return chat_repository.claim_pending_ticket(
                    session,
                    conversation_id,
                    state["employee_id"],
                    self._settings.pending_action_ttl_minutes,
                )

        claimed = await asyncio.to_thread(claim)
        if claimed is None:
            return {
                "pending_ticket": None,
                "outcome": "ticket_cancelled",
                "answer": "There's no ticket waiting for confirmation. Tell me about the problem "
                "and I'll prepare one.",
            }
        draft = TicketDraft.model_validate(claimed["draft"])
        writer = get_stream_writer()
        writer({"type": "tool", "tool": CREATE_TICKET_TOOL, "status": "running"})
        started = time.perf_counter()
        call = ToolResult(call_id="confirmed", name=CREATE_TICKET_TOOL)
        try:
            ticket = await self._tickets.create_confirmed(state["employee_id"], draft)
        except AppError as exc:
            writer({"type": "tool", "tool": CREATE_TICKET_TOOL, "status": "error"})
            call.error = exc.message
            return {
                # Still pending, so "Confirm" can be tried again.
                "pending_ticket": PendingTicket.model_validate(claimed),
                "tool_results": [call],
                "outcome": "error",
                "error": exc.code,
                # A timeout can hide a successful write, so don't claim nothing was saved.
                "answer": "I couldn't confirm that the ticket was created. Please check the "
                "Support Tickets page, and reply Confirm if you'd like me to try again.",
            }
        call.data = ticket.model_dump(mode="json")
        call.duration_ms = round((time.perf_counter() - started) * 1000)
        writer({"type": "tool", "tool": CREATE_TICKET_TOOL, "status": "success"})
        return {
            "pending_ticket": None,
            "tool_results": [call],
            "ticket_id": ticket.ticket_id,
            "outcome": "ticket_created",
            "answer": f"Your ticket **{ticket.ticket_id}** has been created with status "
            f"**{ticket.status.replace('_', ' ').title()}**. You can follow it on the Support "
            "Tickets page.",
        }

    # 8
    async def response_generation(self, state: AgentState) -> dict[str, Any]:
        documents, tool_results = state["documents"], state["tool_results"]
        is_support = state["intent"] == "IT_SUPPORT"
        if not documents and not any(r.data is not None for r in tool_results):
            # Nothing to ground an answer in, so none is generated.
            if is_support:
                return self._support_without_guide(state)
            errors = [r.error for r in tool_results if r.error]
            return self._unanswerable(errors[0] if errors else None)
        generated = await self._generate(state, [])
        if not generated.sufficient_evidence:
            return self._support_without_guide(state) if is_support else self._unanswerable()
        return {"answer": generated.answer, "offer_ticket": is_support}

    async def _generate(self, state: AgentState, problems: list[str]):
        return await self._llm.generate_answer(
            state["query"], state["history"], state["documents"], state["tool_results"], problems
        )

    def _support_without_guide(self, state: AgentState) -> dict[str, Any]:
        return {
            "answer": scope.SUPPORT_WITHOUT_GUIDE_MESSAGE,
            "outcome": "answered",
            "offer_ticket": True,
            "pending_ticket": self._offer(state),
        }

    @staticmethod
    def _unanswerable(message: str | None = None) -> dict[str, Any]:
        return {
            "intent": "UNANSWERABLE",
            "outcome": "unanswerable",
            "answer": message or scope.UNANSWERABLE_MESSAGE,
            "offer_ticket": False,
            "citations": [],
        }

    @staticmethod
    def _offer(state: AgentState) -> PendingTicket:
        return PendingTicket(
            stage="offered", problem=state["query"], created_at=datetime.now(UTC).isoformat()
        )

    # 9
    async def output_validation(self, state: AgentState) -> dict[str, Any]:
        answer = state["answer"]
        validation = await self._validate(state, answer)
        if not validation.ok and not validation.leaked:
            # One corrected attempt; the second result is final.
            generated = await self._generate(state, validation.problems)
            if not generated.sufficient_evidence:
                return self._unanswerable()
            answer = generated.answer
            validation = await self._validate(state, answer)
        if not validation.ok:
            await self._event(
                state,
                "output_rejected",
                "high" if validation.leaked else "medium",
                leaked=validation.leaked,
                problem_count=len(validation.problems),
            )
            return self._unanswerable()

        answer, citations = build_citations(answer, state["documents"])
        update: dict[str, Any] = {"citations": citations, "outcome": "answered"}
        if state.get("offer_ticket"):
            answer = f"{answer}\n\n{scope.OFFER_TICKET_MESSAGE}"
            update["pending_ticket"] = self._offer(state)
        return {**update, "answer": answer}

    async def _validate(self, state: AgentState, answer: str):
        documents, tool_results = state["documents"], state["tool_results"]
        validation = validate_answer(
            answer,
            question=state["query"],
            passages=[
                f"{d.title} {d.section} {d.version} {d.effective_date} {d.content}"
                for d in documents
            ],
            tool_results=[r.model_dump() for r in tool_results],
            internal_prompts=ALL_PROMPTS,
            citation_required=bool(documents) and not any(r.data for r in tool_results),
        )
        if validation.ok and not await self._is_relevant(state, answer):
            validation.problems.append("the answer does not address the question")
        return validation

    async def _is_relevant(self, state: AgentState, answer: str) -> bool:
        question = state["analysis"].search_query or state["query"]

        def similarity() -> float:
            a, b = self._embedder.embed_documents([question, answer])
            return sum(x * y for x, y in zip(a, b, strict=True))

        return await asyncio.to_thread(similarity) >= self._embedder.min_answer_similarity

    # 10
    async def pii_redaction(self, state: AgentState) -> dict[str, Any]:
        allowlist = self._settings.pii_allowlist_set
        result = redact_pii(state["answer"], allowlist)
        if result.found:
            await self._event(state, "pii_redacted_output", "medium", types=sorted(result.counts))
        citations = [
            c.model_copy(update={"excerpt": redact_pii(c.excerpt, allowlist).text})
            for c in state.get("citations", [])
        ]
        return {"answer": result.text, "citations": citations}

    # 11
    async def final_response(self, state: AgentState) -> dict[str, Any]:
        log_event(
            logger,
            "agent_completed",
            intent=state.get("intent"),
            outcome=state["outcome"],
            error=state.get("error"),
            documents=len(state.get("documents", [])),
            citations=len(state.get("citations", [])),
            tools=[r.name for r in state.get("tool_results", [])],
        )
        return {"intent": state.get("intent", "UNANSWERABLE")}

    # Helpers
    @staticmethod
    def _refuse(outcome: str, message: str, error: str | None = None) -> dict[str, Any]:
        return {"outcome": outcome, "answer": message, "error": error}

    async def _block(self, state: AgentState, layer: str, rules: tuple[str, ...]) -> dict[str, Any]:
        await self._event(state, "prompt_injection", "high", layer=layer, rules=list(rules))
        return {
            "intent": "PROMPT_INJECTION",
            **self._refuse("blocked", scope.INJECTION_MESSAGE),
        }

    async def _event(self, state: AgentState, event: str, severity: Any, **details: Any) -> None:
        await self._events.record(
            event,
            severity,
            employee_id=state["employee_id"],
            conversation_id=state["conversation_id"],
            **details,
        )
