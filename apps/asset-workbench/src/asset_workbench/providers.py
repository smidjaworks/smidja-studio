"""The LLM providers the picker offers, each a preset over the client of the API it speaks.

The list is data, ``providers.json`` beside this module, in dropdown order: each provider's id,
label, API, base URL, default model and whether a key is wanted (``needs_key``) or may be given
(``takes_key``), and which one is the default.
A provider speaks OpenAI's ``/v1/chat/completions`` (``api`` left out: every local server and most
hosted ones copy it) or Anthropic's messages (``"api": "anthropic"``);
``services/llm_models.py`` builds the client each wants. The base URLs and default models are starting points the user
can edit in the settings page; they drift, so they are convenience, not contract.

What a provider is, how its list is read and how its models are listed is ``workbench_llm``'s;
this module only reads the app's list. Each lists its models through the source of its API
(``GET {base_url}/models``, or Anthropic's ``/v1/models``), which the model registry
(``services/model_service.py``) asks.

``local`` keeps the old behaviour (Ollama's endpoint, no key) and stays the default so an
existing install is unchanged. ``custom`` fills nothing in, for an endpoint the registry doesn't
know.
"""

from __future__ import annotations

from pathlib import Path

from workbench_llm import Api, ProviderRegistry, ProviderRow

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


def api_of(provider: str) -> Api:
    """The API a provider speaks; ``openai`` for one the registry does not list."""
    return PROVIDERS.get(provider).api if provider in PROVIDERS else "openai"


def needs_key(provider: str) -> bool:
    return provider in PROVIDERS and PROVIDERS.get(provider).needs_key


def takes_key(provider: str) -> bool:
    """Whether a provider that needs no key may be given one: its addresses are the person's own."""
    return provider in PROVIDERS and PROVIDERS.get(provider).takes_key


def key_scope(provider: str, base_url: str) -> str:
    """What a provider's key is kept under (``llm:<scope>`` in the keyring): the provider, whose
    connections share it; for one of any address (``takes_key``) the address too, since each is
    another service, and a key given for one must not go to the next."""
    return f"{provider}@{base_url.rstrip('/')}" if takes_key(provider) else provider


def base_url_of(provider: str) -> str:
    """A provider's own base URL, or "" for one the registry does not list (or custom)."""
    return PROVIDERS.get(provider).base_url if provider in PROVIDERS else ""
