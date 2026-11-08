"""A thin wrapper over the OpenAI SDK, pointed wherever the user says.

``base_url`` is the whole point: the same client talks to a local Ollama, LM
Studio, or vLLM server, or a cloud endpoint, depending on the URL. Anything with a
``complete(messages) -> str`` method can stand in for :class:`Client`, which is how
the tests stay off the network.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionToolParam

# The default local guess: Ollama's OpenAI-compatible endpoint. Overridden by the
# --base-url flag for LM Studio, vLLM, or a cloud service.
DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_TEMPERATURE = 0.9


@dataclass(frozen=True)
class ToolCall:
    """One tool the model asked to call: its call id, the tool's name and its arguments. When the
    arguments the model wrote are not a JSON object, ``args`` is None, ``error`` says why and
    ``raw`` is what it wrote; nothing is guessed."""

    id: str
    name: str
    args: dict | None
    error: str = ""
    raw: str = ""


@dataclass(frozen=True)
class Reply:
    """What the model answered with tools offered: its text, and the tools it asked to call."""

    text: str
    calls: list[ToolCall] = field(default_factory=list)


class ToolsRefused(RuntimeError):
    """The backend or the model does not take tools (a model with no tool support, say)."""


def _call(raw) -> ToolCall:
    written = raw.function.arguments or "{}"
    try:
        args = json.loads(written)
    except ValueError as exc:
        return ToolCall(
            raw.id, raw.function.name, None, f"its arguments are not JSON: {exc}", written
        )
    if not isinstance(args, dict):
        return ToolCall(raw.id, raw.function.name, None, "its arguments are not an object", written)
    return ToolCall(raw.id, raw.function.name, args, raw=written)


class Client:
    """Call an OpenAI-compatible chat-completions endpoint."""

    def __init__(
        self,
        *,
        model: str,
        base_url: str = DEFAULT_BASE_URL,
        api_key: str | None = None,
        temperature: float = DEFAULT_TEMPERATURE,
        force_json: bool = False,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        # Imported here so the package imports (and --dry-run runs) even where the
        # SDK is unhappy, and so a missing key is only fatal at call time.
        import openai

        self.model = model
        self.temperature = temperature
        self.force_json = force_json
        # Local servers ignore the key but the SDK still requires a non-empty one;
        # the env var lets a cloud key stay out of the command line and manifests.
        key = api_key or os.environ.get("OPENAI_API_KEY") or "not-needed-for-local"
        # Left to the SDK's own defaults (long timeout, two retries) unless a
        # caller that wants a fast answer, like a connection check, says otherwise.
        options: dict = {}
        if timeout is not None:
            options["timeout"] = timeout
        if max_retries is not None:
            options["max_retries"] = max_retries
        self._client = openai.OpenAI(base_url=base_url, api_key=key, **options)
        # Per thread, so two calls running at once each read back their own counts.
        self._last = threading.local()

    @property
    def usage(self) -> dict | None:
        """Token counts of this thread's last call, ``{"prompt_tokens", "completion_tokens"}``,
        or ``None`` while unknown (the server sent none, or a stream is still running)."""
        return getattr(self._last, "usage", None)

    def _took(self, usage) -> None:
        self._last.usage = (
            None
            if usage is None
            else {
                "prompt_tokens": getattr(usage, "prompt_tokens", None) or 0,
                "completion_tokens": getattr(usage, "completion_tokens", None) or 0,
            }
        )

    def _kwargs(self, messages: list[dict[str, str]]) -> dict:
        kwargs: dict = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": messages,
        }
        # Only ask for JSON mode when told to: many local backends reject the
        # parameter, and the parser copes with plain text either way.
        if self.force_json:
            kwargs["response_format"] = {"type": "json_object"}
        return kwargs

    def complete(self, messages: list[dict[str, str]]) -> str:
        """Send the messages and return the assistant's text."""
        self._took(None)
        response = self._client.chat.completions.create(**self._kwargs(messages))
        self._took(response.usage)
        return response.choices[0].message.content or ""

    def complete_tools(self, messages: list[dict], tools: list[dict]) -> Reply:
        """Send the messages with ``tools`` offered (OpenAI's shape: ``{type: "function",
        function: {name, description, parameters}}``) and return the text and the calls asked
        for. ``messages`` may hold the assistant's earlier calls and the tools' answers (``role:
        "tool"``). Raises :class:`ToolsRefused` when the backend will not take tools."""
        import openai

        self._took(None)
        kwargs = self._kwargs(messages)
        kwargs.pop("response_format", None)  # a JSON-only reply leaves no room for calls
        try:
            offered = cast("list[ChatCompletionToolParam]", tools)  # OpenAI's shape, as said
            response = self._client.chat.completions.create(
                tools=offered, tool_choice="auto", **kwargs
            )
        except openai.BadRequestError as exc:
            if "tool" in str(exc).lower():
                raise ToolsRefused(str(exc)) from exc
            raise
        self._took(response.usage)
        message = response.choices[0].message
        calls = [_call(raw) for raw in (message.tool_calls or []) if raw.type == "function"]
        return Reply(message.content or "", calls)

    def stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        """Send the messages and yield the reply's text as it arrives.

        The request is made here, not on first iteration, so a caller can tell
        "connected, waiting for the first token" from "still connecting".
        """
        self._took(None)
        # Asks for the counts in a last chunk; a backend that does not know the option ignores it.
        response = self._client.chat.completions.create(
            stream=True, stream_options={"include_usage": True}, **self._kwargs(messages)
        )

        def deltas() -> Iterator[str]:
            try:
                for chunk in response:
                    # The usage arrives on a final chunk with no choices.
                    if getattr(chunk, "usage", None):
                        self._took(chunk.usage)
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
            finally:
                response.close()

        return deltas()
