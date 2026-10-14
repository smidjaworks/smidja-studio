"""The LLM providers the picker offers, each a preset over the same client.

Every provider here speaks the OpenAI-compatible ``/v1/chat/completions`` shape,
so they all reuse ``prompt_forge.Client`` unchanged -- a provider is nothing more
than a base URL, a sensible default model, and whether a key is wanted. The
base URLs and default models are starting points the user can edit in the
settings dialog; they drift, so they are convenience, not contract.

``local`` keeps the old behaviour (Ollama's endpoint, no key) and stays the
default so an existing install is unchanged. ``custom`` fills nothing in, for an
endpoint the registry doesn't know.
"""

from __future__ import annotations

# id -> (label, base_url, default_model, needs_key). Order is the dropdown order.
PROVIDERS: dict[str, dict] = {
    "local": {
        "label": "Local (Ollama / LM Studio / vLLM)",
        "base_url": "http://127.0.0.1:11434/v1",
        "default_model": "",
        "needs_key": False,
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "needs_key": True,
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "needs_key": True,
    },
    "glm": {
        "label": "GLM (Zhipu)",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "default_model": "glm-4-flash",
        "needs_key": True,
    },
    "togetherai": {
        "label": "Together AI",
        "base_url": "https://api.together.xyz/v1",
        "default_model": "",
        "needs_key": True,
    },
    "custom": {
        "label": "Custom",
        "base_url": "",
        "default_model": "",
        "needs_key": False,
    },
}

DEFAULT_PROVIDER = "local"


def is_known(provider: str) -> bool:
    return provider in PROVIDERS


def public_list() -> list[dict]:
    """The registry as the settings page consumes it, in dropdown order."""
    return [{"id": pid, **preset} for pid, preset in PROVIDERS.items()]
