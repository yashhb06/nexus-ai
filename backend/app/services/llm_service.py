"""LLM provider interface and the Anthropic Claude implementation."""

import logging
import time
from typing import Any, Protocol, TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from app.agent import prompts
from app.core.config import Settings
from app.core.exceptions import LLMError, LLMRefusalError, LLMTimeoutError
from app.core.logging import log_event
from app.rag.retrieval import RetrievedChunk
from app.schemas.agent import (
    GroundedAnswer,
    HistoryMessage,
    PendingTicket,
    QueryAnalysis,
    SecurityVerdict,
    TicketDraft,
    ToolCall,
    ToolResult,
    ToolSpec,
    ToolTurn,
)

logger = logging.getLogger("nexus.llm")
T = TypeVar("T", bound=BaseModel)


class LLMProvider(Protocol):
    name: str
    is_mock: bool

    async def analyze(
        self, query: str, history: list[HistoryMessage], pending: PendingTicket | None
    ) -> QueryAnalysis: ...

    async def assess_security(self, text: str) -> SecurityVerdict: ...

    async def select_tools(
        self,
        query: str,
        history: list[HistoryMessage],
        tools: list[ToolSpec],
        previous: ToolTurn | None,
        results: list[ToolResult],
    ) -> ToolTurn: ...

    async def generate_answer(
        self,
        query: str,
        history: list[HistoryMessage],
        chunks: list[RetrievedChunk],
        tool_results: list[ToolResult],
        problems: list[str],
    ) -> GroundedAnswer: ...

    async def draft_ticket(
        self, problem: str, history: list[HistoryMessage], previous: TicketDraft | None
    ) -> TicketDraft: ...


class AnthropicProvider:
    is_mock = False

    def __init__(self, settings: Settings, client: anthropic.AsyncAnthropic | None = None) -> None:
        self.name = f"anthropic:{settings.llm_model}"
        self._model = settings.llm_model
        self._router_model = settings.llm_router_model or settings.llm_model
        # With no explicit key the SDK uses its own lookup (environment, `ant auth login`).
        self._client = client or anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.llm_timeout_seconds,
            max_retries=1,
        )

    async def analyze(self, query, history, pending):
        content = prompts.analysis_block(query, history, pending)
        return await self._structured(
            "analyze", self._router_model, prompts.ANALYSIS_PROMPT, content, QueryAnalysis, "low"
        )

    async def assess_security(self, text):
        content = prompts.question_block(text, [])
        return await self._structured(
            "security", self._router_model, prompts.SECURITY_PROMPT, content, SecurityVerdict, "low"
        )

    async def generate_answer(self, query, history, chunks, tool_results, problems):
        content = prompts.answer_block(query, history, chunks, tool_results, problems)
        return await self._structured(
            "answer", self._model, prompts.ANSWER_PROMPT, content, GroundedAnswer, "medium"
        )

    async def draft_ticket(self, problem, history, previous):
        content = prompts.ticket_block(problem, history, previous)
        return await self._structured(
            "ticket", self._model, prompts.TICKET_PROMPT, content, TicketDraft, "low"
        )

    async def select_tools(self, query, history, tools, previous, results):
        if previous is None:
            transcript: list[Any] = [
                {"role": "user", "content": prompts.question_block(query, history)}
            ]
        else:
            tool_results = [
                {
                    "type": "tool_result",
                    "tool_use_id": r.call_id,
                    "content": r.error or prompts.neutralise(str(r.data)),
                    "is_error": r.error is not None,
                }
                for r in results
            ]
            transcript = [*previous.transcript, {"role": "user", "content": tool_results}]
        response = await self._call(
            "select_tools",
            self._client.beta.messages.create,
            model=self._model,
            system=prompts.TOOL_PROMPT,
            messages=transcript,
            tools=[t.model_dump() for t in tools],
            max_tokens=4000,
            output_config={"effort": "low"},
        )
        # Tool calls are complete only when the turn stopped in order to use tools.
        calls = (
            [
                ToolCall(id=b.id, name=b.name, arguments=dict(b.input))
                for b in response.content
                if b.type == "tool_use"
            ]
            if response.stop_reason == "tool_use"
            else []
        )
        transcript = [*transcript, {"role": "assistant", "content": response.content}]
        return ToolTurn(calls=calls, transcript=transcript)

    async def _structured(
        self, purpose: str, model: str, system: str, content: str, schema: type[T], effort: str
    ) -> T:
        for _ in range(2):  # a schema failure is worth exactly one resend
            try:
                response = await self._call(
                    purpose,
                    self._client.beta.messages.parse,
                    model=model,
                    system=system,
                    messages=[{"role": "user", "content": content}],
                    max_tokens=8000,
                    output_config={"effort": effort},
                    output_format=schema,
                )
            except ValidationError:  # cut-off JSON
                continue
            if response.stop_reason == "end_turn" and response.parsed_output is not None:
                return response.parsed_output
        raise LLMError()

    async def _call(self, purpose: str, method: Any, **params: Any) -> Any:
        if "haiku" not in params["model"]:
            # Retries a safety decline on Anthropic's recommended model. Not offered for Haiku.
            params |= {"fallbacks": "default", "betas": ["server-side-fallback-2026-07-01"]}
        started = time.perf_counter()
        status = "error"
        try:
            response = await method(**params)
            status = str(response.stop_reason)
        except anthropic.APITimeoutError as exc:
            status = "timeout"
            raise LLMTimeoutError() from exc
        except anthropic.AuthenticationError as exc:
            raise LLMError("The AI service is not configured correctly.") from exc
        except anthropic.APIStatusError as exc:
            status = f"http_{exc.status_code}"
            raise LLMError() from exc
        except (anthropic.APIConnectionError, anthropic.AnthropicError) as exc:
            raise LLMError() from exc
        except TypeError as exc:
            # The SDK raises TypeError when it finds no credentials at all.
            if "authentication" not in str(exc).lower():
                raise
            raise LLMError("The AI service is not configured correctly.") from exc
        finally:
            log_event(
                logger,
                "llm_call",
                purpose=purpose,
                model=params["model"],
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
        if response.stop_reason == "refusal":
            raise LLMRefusalError()
        return response


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        from app.services.llm_mock import MockLLMProvider

        return MockLLMProvider()
    return AnthropicProvider(settings)
