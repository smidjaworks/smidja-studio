"""A thin wrapper over the OpenAI SDK, pointed wherever the user says.

``base_url`` is the whole point: the same client talks to a local Ollama, LM
Studio, or vLLM server, or a cloud endpoint, depending on the URL. Anything with a
``complete(messages) -> str`` method can stand in for :class:`Client`, which is how
the tests stay off the network.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

# The default local guess: Ollama's OpenAI-compatible endpoint. Overridden by the
# --base-url flag for LM Studio, vLLM, or a cloud service.
DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_TEMPERATURE = 0.9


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
        response = self._client.chat.completions.create(**self._kwargs(messages))
        return response.choices[0].message.content or ""

    def stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        """Send the messages and yield the reply's text as it arrives.

        The request is made here, not on first iteration, so a caller can tell
        "connected, waiting for the first token" from "still connecting".
        """
        response = self._client.chat.completions.create(stream=True, **self._kwargs(messages))

        def deltas() -> Iterator[str]:
            try:
                for chunk in response:
                    # Some backends send a final chunk with no choices (usage).
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
            finally:
                response.close()

        return deltas()
