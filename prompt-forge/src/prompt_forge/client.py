"""A thin wrapper over the OpenAI SDK, pointed wherever the user says.

``base_url`` is the whole point: the same client talks to a local Ollama, LM
Studio, or vLLM server, or a cloud endpoint, depending on the URL. Anything with a
``complete(messages) -> str`` method can stand in for :class:`Client`, which is how
the tests stay off the network.
"""

from __future__ import annotations

import os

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
        self._client = openai.OpenAI(base_url=base_url, api_key=key)

    def complete(self, messages: list[dict[str, str]]) -> str:
        """Send the messages and return the assistant's text."""
        kwargs: dict = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": messages,
        }
        # Only ask for JSON mode when told to: many local backends reject the
        # parameter, and the parser copes with plain text either way.
        if self.force_json:
            kwargs["response_format"] = {"type": "json_object"}
        response = self._client.chat.completions.create(**kwargs)
        return response.choices[0].message.content or ""
