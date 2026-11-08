"""The LLM providers the picker offers, each a preset over the same client.

The list is data, ``providers.json`` beside this module, in dropdown order: each provider's id,
label, base URL, default model and whether a key is wanted, and which one is the default. Every
provider there speaks the OpenAI-compatible ``/v1/chat/completions`` shape, so they all reuse
``prompt_forge.Client`` unchanged. The base URLs and default models are starting points the user
can edit in the settings dialog; they drift, so they are convenience, not contract.

What a provider is, how its list is read and how its models are listed is ``workbench_llm``'s;
this module only reads the app's list. Each lists its models with ``GET {base_url}/models``
(``OpenAICompatibleModels``, the default source), which the model registry
(``services/model_service.py``) asks.

``local`` keeps the old behaviour (Ollama's endpoint, no key) and stays the default so an
existing install is unchanged. ``custom`` fills nothing in, for an endpoint the registry doesn't
know.
"""

from __future__ import annotations

from pathlib import Path

from workbench_llm import ProviderRegistry, ProviderRow

PROVIDERS = ProviderRegistry.read(Path(__file__).with_name("providers.json"))
DEFAULT_PROVIDER = PROVIDERS.default


def is_known(provider: str) -> bool:
    return provider in PROVIDERS


def public_list() -> list[ProviderRow]:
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
