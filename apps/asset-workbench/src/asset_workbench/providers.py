"""The LLM providers the picker offers, each a preset over the same client.

Every provider here speaks the OpenAI-compatible ``/v1/chat/completions`` shape,
so they all reuse ``prompt_forge.Client`` unchanged -- a provider is nothing more
than a base URL, a sensible default model, and whether a key is wanted. The
base URLs and default models are starting points the user can edit in the
settings dialog; they drift, so they are convenience, not contract.

What a provider is, and how its models are listed, is ``workbench_llm``'s; this module is only
the app's list of them. Each lists its models with ``GET {base_url}/models``
(``OpenAICompatibleModels``, the default source), which the model registry
(``services/model_service.py``) asks.

``local`` keeps the old behaviour (Ollama's endpoint, no key) and stays the
default so an existing install is unchanged. ``custom`` fills nothing in, for an
endpoint the registry doesn't know.
"""

from __future__ import annotations

from workbench_llm import Provider, ProviderRegistry

DEFAULT_PROVIDER = "local"

# Order is the dropdown order.
PROVIDERS = ProviderRegistry(
    [
        Provider("local", "Local (Ollama / LM Studio / vLLM)", "http://127.0.0.1:11434/v1"),
        Provider("openai", "OpenAI", "https://api.openai.com/v1", "gpt-4o-mini", needs_key=True),
        Provider(
            "deepseek", "DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", needs_key=True
        ),
        Provider(
            "glm",
            "GLM (Zhipu)",
            "https://open.bigmodel.cn/api/paas/v4",
            "glm-4-flash",
            needs_key=True,
        ),
        Provider("togetherai", "Together AI", "https://api.together.xyz/v1", needs_key=True),
        Provider("custom", "Custom"),
    ],
    default=DEFAULT_PROVIDER,
)


def is_known(provider: str) -> bool:
    return provider in PROVIDERS


def public_list() -> list[dict]:
    """The registry as the settings page consumes it, in dropdown order."""
    return PROVIDERS.described()


def label_of(provider: str) -> str:
    """A provider's name, or "" for one the registry does not list."""
    return PROVIDERS.get(provider).label if provider in PROVIDERS else ""


def needs_key(provider: str) -> bool:
    return provider in PROVIDERS and PROVIDERS.get(provider).needs_key


def base_url_of(provider: str) -> str:
    """A provider's own base URL, or "" for one the registry does not list (or custom)."""
    return PROVIDERS.get(provider).base_url if provider in PROVIDERS else ""
