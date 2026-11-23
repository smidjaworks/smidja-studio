"""The writer's model as PydanticAI takes it (docs/adr/0001): built from the settings' provider,
base URL, key and timeout, and audited on every request.

The board chat's turn runs on PydanticAI (``workbench_agent.run_turn``), which speaks each
provider's format. A provider names its API (``providers.json``'s ``api``, the ADR's phase 3): an
OpenAI-compatible one is an ``OpenAIChatModel`` at the provider's base URL, Anthropic an
``AnthropicModel`` on Anthropic's own client.

:class:`AuditedModel` writes the same line to the audit trail as the completer's calls do (source
``llm``: the model, what was sent, the tokens in and out, the calls asked for), so the log dock's
token count and ``token_use`` go on counting the chat.

Calls outside the chat (prompts, tags, looks, story, build) take a :class:`Completer`: prompt-forge's
``complete(messages)`` and ``stream(messages)`` over the same audited model (the ADR's phase 4), so
every call to a model says its provider and its *use* (:data:`USES`), and is priced alike.
"""

from __future__ import annotations

import asyncio
import contextvars
import queue
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator, Mapping
from concurrent.futures import Future
from contextlib import asynccontextmanager
from typing import TypedDict

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    PartDeltaEvent,
    PartStartEvent,
    SystemPromptPart,
    TextPart,
    TextPartDelta,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model, ModelRequestParameters, StreamedResponse
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

from workbench_audit import record

from .. import providers

# A local server has no key; the client still wants one.
NO_KEY = "not-needed-for-local"

Builder = Callable[[dict], Model]

# Which part of the workbench asked a model, as the trail counts it (``token_use.use``). A call names
# its own; one not listed here is refused, so the usage page never shows an unknown.
USES = (
    "board.chat",
    "prompts.write",
    "prompts.chat",
    "prompts.improve",
    "prompts.from_sources",
    "prompts.motion",
    "prompts.variant",
    "recipes.plan",
    "tags.sort",
    "looks.likeness",
    "looks.group",
    "looks.add",
    "frames.likeness",
    "story.steps",
)

# prompt-forge's client wrote at this temperature; the completer keeps it.
TEMPERATURE = 0.9


def built(settings: dict) -> Model:
    """The model the settings name, at their base URL, with their key, timeout and retries, on
    the client of the API its provider speaks."""
    if providers.api_of(settings.get("llm_provider") or "") == "anthropic":
        return _anthropic(settings)
    return _openai(settings)


class _ClientOptions(TypedDict, total=False):
    timeout: float
    max_retries: int


def _client_options(settings: Mapping[str, object]) -> _ClientOptions:
    options: _ClientOptions = {}
    timeout = settings.get("llm_timeout")
    if isinstance(timeout, int | float) and timeout:
        options["timeout"] = float(timeout)
    retries = settings.get("llm_max_retries")
    if isinstance(retries, int):
        options["max_retries"] = retries
    return options


def _text(settings: Mapping[str, object], key: str) -> str:
    value = settings.get(key)
    return value if isinstance(value, str) else ""


def _openai(settings: Mapping[str, object]) -> Model:
    from openai import AsyncOpenAI
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    client = AsyncOpenAI(
        base_url=_text(settings, "llm_base_url") or None,
        api_key=_text(settings, "llm_api_key") or NO_KEY,
        **_client_options(settings),
    )
    return OpenAIChatModel(
        _text(settings, "llm_model"), provider=OpenAIProvider(openai_client=client)
    )


def _anthropic(settings: Mapping[str, object]) -> Model:
    """Anthropic's messages API. Its SDK adds ``/v1`` itself, so a base URL that ends in it (as
    an OpenAI-style one would) is taken without."""
    from anthropic import AsyncAnthropic
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider

    base_url = _text(settings, "llm_base_url").rstrip("/").removesuffix("/v1") or None
    client = AsyncAnthropic(
        base_url=base_url,
        api_key=_text(settings, "llm_api_key") or None,
        **_client_options(settings),
    )
    return AnthropicModel(
        _text(settings, "llm_model"), provider=AnthropicProvider(anthropic_client=client)
    )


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
            self._failed(aim, started, failed)
            raise
        self._done(aim, started, response)
        return response

    @asynccontextmanager
    async def request_stream(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
        run_context=None,
    ) -> AsyncIterator[StreamedResponse]:
        """A streamed request, its line written once the stream is over (or left)."""
        aim = f"{self.model} · {sent_chars(messages)} chars in"
        started = time.perf_counter()
        try:
            async with self.wrapped.request_stream(
                messages, model_settings, model_request_parameters, run_context
            ) as streamed:
                yield streamed
        except Exception as failed:
            self._failed(aim, started, failed)
            raise
        self._done(aim, started, streamed.get())

    def _done(self, aim: str, started: float, response: ModelResponse) -> None:
        record(
            "llm",
            "request",
            target=aim,
            status=outcome(response),
            duration_ms=_ms(started),
            detail=self._used(response),
        )

    @staticmethod
    def _failed(aim: str, started: float, failed: BaseException) -> None:
        record(
            "llm",
            "request",
            level="error",
            target=aim,
            status="failed",
            duration_ms=_ms(started),
            detail={"error": f"{type(failed).__name__}: {failed}"[:2000]},
        )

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


# ---- the completer -------------------------------------------------------------------------------


class Completer:
    """prompt-forge's client as its functions call it (``complete(messages) -> str``,
    ``stream(messages)``), over a PydanticAI model.

    ``messages`` are OpenAI's (``{role, content}``, text only). Requests run on one event loop of
    the app's (:func:`_loop`), so a model's async HTTP client lives on one loop however many calls
    a completer makes and whichever thread makes them; each runs in its caller's context, so its
    line in the audit trail is filed under the caller's request.
    """

    def __init__(self, model: Model, temperature: float | None = TEMPERATURE) -> None:
        """``temperature`` None sends none: for a model that refuses sampling settings."""
        self.model = model
        self.settings = (
            ModelSettings(temperature=temperature) if temperature is not None else ModelSettings()
        )

    def complete(self, messages: list[dict]) -> str:
        """The model's reply to ``messages``, as text."""
        from pydantic_ai.direct import model_request

        asked = model_request(
            self.model, as_messages(messages), model_settings=self.settings, instrument=False
        )
        return _submit(asked).result().text or ""

    def stream(self, messages: list[dict]) -> Iterator[str]:
        """The reply's text as it arrives. The request is made here, so a failure to connect is
        raised here, not on the first piece (prompt-forge's client does the same)."""
        return _Stream(self, as_messages(messages)).open()


class _Stream:
    """One streamed reply, pumped on the app's loop into a queue the caller's thread reads."""

    END = object()

    def __init__(self, completer: Completer, messages: list[ModelMessage]) -> None:
        self.completer = completer
        self.messages = messages
        self.pieces: queue.Queue = queue.Queue()
        self.opened: Future = Future()
        self.left = threading.Event()

    def open(self) -> Iterator[str]:
        _submit(self._pump())
        self.opened.result()
        return self._pieces()

    async def _pump(self) -> None:
        from pydantic_ai.direct import model_request_stream

        completer = self.completer
        try:
            async with model_request_stream(
                completer.model, self.messages, model_settings=completer.settings, instrument=False
            ) as streamed:
                self.opened.set_result(None)
                async for event in streamed:
                    if self.left.is_set():
                        break
                    piece = text_of(event)
                    if piece:
                        self.pieces.put(piece)
        except Exception as failed:  # noqa: BLE001 -- handed to the caller's thread
            if not self.opened.done():
                self.opened.set_exception(failed)
                return
            self.pieces.put(failed)
            return
        self.pieces.put(self.END)

    def _pieces(self) -> Iterator[str]:
        try:
            while True:
                piece = self.pieces.get()
                if piece is self.END:
                    return
                if isinstance(piece, BaseException):
                    raise piece
                yield piece
        finally:
            self.left.set()


def text_of(event) -> str:
    """The text a stream's event adds."""
    if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
        return event.part.content
    if isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
        return event.delta.content_delta
    return ""


def as_messages(messages: list[dict]) -> list[ModelMessage]:
    """OpenAI's ``{role, content}`` messages as PydanticAI's: system and user lines gathered into
    a request, each assistant line a response."""
    out: list[ModelMessage] = []
    asked: list = []
    for message in messages:
        role, content = message.get("role"), message.get("content") or ""
        if role == "assistant":
            if asked:
                out.append(ModelRequest(parts=asked))
                asked = []
            out.append(ModelResponse(parts=[TextPart(content)]))
        elif role == "system":
            asked.append(SystemPromptPart(content))
        else:
            asked.append(UserPromptPart(content))
    if asked:
        out.append(ModelRequest(parts=asked))
    return out


_LOOP: asyncio.AbstractEventLoop | None = None
_LOOP_LOCK = threading.Lock()


def _loop() -> asyncio.AbstractEventLoop:
    """The app's one event loop for completers' requests, on a thread of its own."""
    global _LOOP
    with _LOOP_LOCK:
        if _LOOP is None:
            _LOOP = asyncio.new_event_loop()
            threading.Thread(target=_LOOP.run_forever, name="llm-loop", daemon=True).start()
        return _LOOP


def _submit(coroutine) -> Future:
    """``coroutine`` run on the app's loop in a copy of this thread's context."""
    context = contextvars.copy_context()
    loop = _loop()
    done: Future = Future()

    def settle(task: asyncio.Task) -> None:
        if task.cancelled():
            done.cancel()
        elif task.exception() is not None:
            done.set_exception(task.exception())
        else:
            done.set_result(task.result())

    def start() -> None:
        loop.create_task(coroutine, context=context).add_done_callback(settle)

    loop.call_soon_threadsafe(start)
    return done
