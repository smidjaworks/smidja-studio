"""LLM providers and the models each offers, for a host that talks to OpenAI-compatible servers.

A ``Provider`` is a preset (base URL, default model, whether a key is wanted) with a
``ModelSource``, the one interface its models are listed through. ``ProviderRegistry`` holds the
providers a host offers; ``ModelRegistry`` lists a provider's models, lays the host's knowledge
over them and remembers what a call showed. Standard library only; the host keeps keys and builds
its own clients.
"""

from __future__ import annotations

from .errors import BadRegistry, ListingFailed, LlmRegistryError, UnknownProvider
from .model import (
    TOOLS,
    ModelInfo,
    ModelRow,
    ModelSource,
    Provider,
    ProviderRow,
    Sees,
    Tools,
    model_from,
)
from .registry import ModelRegistry, ProviderRegistry
from .sources import LayeredModels, OpenAICompatibleModels, StaticModels, fetch_json, merge

__all__ = [
    "TOOLS",
    "BadRegistry",
    "LayeredModels",
    "ListingFailed",
    "LlmRegistryError",
    "ModelInfo",
    "ModelRegistry",
    "ModelRow",
    "ModelSource",
    "OpenAICompatibleModels",
    "Provider",
    "ProviderRegistry",
    "ProviderRow",
    "Sees",
    "StaticModels",
    "Tools",
    "UnknownProvider",
    "fetch_json",
    "merge",
    "model_from",
]
