"""The writer's model as PydanticAI takes it (docs/adr/0001): built from the settings' provider,
base URL, key and timeout, and audited on every request.

The board chat's turn runs on PydanticAI (``workbench_agent.run_turn``), which speaks each
provider's format. Every provider the app lists today speaks OpenAI's, so the model is an
``OpenAIChatModel`` at the provider's base URL; a provider's own API (Anthropic, Gemini) comes
with a provider's ``api`` (the ADR's phase 3).

:class:`AuditedModel` writes the same line to the audit trail as the completer's calls do (source
``llm``: the model, what was sent, the tokens in and out, the calls asked for), so the log dock's
token count and ``token_counts`` go on counting the chat.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model, ModelRequestParameters
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

from workbench_audit import record

# A local server has no key; the client still wants one.
NO_KEY = "not-needed-for-local"

Builder = Callable[[dict], Model]


def built(settings: dict) -> Model:
    """The model the settings name, at their base URL, with their key, timeout and retries."""
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    options: dict = {}
    if settings.get("llm_timeout"):
        options["timeout"] = settings["llm_timeout"]
    if settings.get("llm_max_retries") is not None:
        options["max_retries"] = settings["llm_max_retries"]
    client = AsyncOpenAI(
        base_url=settings["llm_base_url"], api_key=settings["llm_api_key"] or NO_KEY, **options
    )
    return OpenAIChatModel(settings["llm_model"], provider=OpenAIProvider(openai_client=client))


class AuditedModel(WrapperModel):
    """A model whose every request is a line in the audit trail (source ``llm``)."""

    def __init__(self, wrapped: Model, model: str, provider: str, use: str = "") -> None:
        super().__init__(wrapped)
        self.model = model
        self.provider_id = provider
        self.use = use

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        aim = f"{self.model} · {sent_chars(messages)} chars in"
        started = time.perf_counter()
        try:
            response = await self.wrapped.request(
                messages, model_settings, model_request_parameters
            )
        except Exception as failed:
            record(
                "llm",
                "request",
                level="error",
                target=aim,
                status="failed",
                duration_ms=_ms(started),
                detail={"error": f"{type(failed).__name__}: {failed}"[:2000]},
            )
            raise
        record(
            "llm",
            "request",
            target=aim,
            status=outcome(response),
            duration_ms=_ms(started),
            detail=self._used(response),
        )
        return response

    def _used(self, response: ModelResponse) -> dict:
        """What the request used, as the trail counts it (``token_use``)."""
        usage = response.usage
        detail = {
            "model": self.model,
            "provider": self.provider_id,
            "use": self.use,
            "tokens_in": usage.input_tokens or 0,
            "tokens_out": usage.output_tokens or 0,
            "cache_in": usage.cache_read_tokens or 0,
            "searches": getattr(usage, "web_searches", 0) or 0,
        }
        cost = _cost(response)
        if cost is not None:
            detail["cost"] = cost
        return detail


def _cost(response: ModelResponse) -> float | None:
    """PydanticAI's estimate of what a request cost, in US dollars; None for a model its price
    list does not know."""
    try:
        price = response.cost()
    except Exception:  # noqa: BLE001 -- an unknown model or provider has no price
        return None
    total = getattr(price, "total_price", price)
    return float(total) if total is not None else None


def sent_chars(messages: list[ModelMessage]) -> int:
    """How much text a request carries: what the person and the tools said, what the model
    said back."""
    total = 0
    for message in messages:
        for part in message.parts:
            content = getattr(part, "content", None)
            if isinstance(part, (UserPromptPart, ToolReturnPart, TextPart)) and isinstance(
                content, str
            ):
                total += len(content)
        if isinstance(message, ModelRequest) and message.instructions:
            total += len(message.instructions)
    return total


def outcome(response: ModelResponse) -> str:
    """The audit line's status: the tokens out, and the calls the model asked for."""
    asked = [part.tool_name for part in response.parts if isinstance(part, ToolCallPart)]
    tokens = response.usage.output_tokens or 0
    return f"{tokens} tokens out · {', '.join(asked) or 'no tools'}"


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
