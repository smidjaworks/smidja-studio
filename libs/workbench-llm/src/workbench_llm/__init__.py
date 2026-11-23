"""LLM providers, the models each offers and what each model can do.

A ``Provider`` is a preset (the API it speaks, base URL, default model, whether a key is wanted)
with a ``ModelSource``, the one interface its models are listed through. ``ProviderRegistry``
holds the providers a host offers; ``ModelCatalog`` is the host's written-down knowledge of model
families (tools, images, temperature, thinking, window); ``ModelRegistry`` lists a provider's
models, lays the catalog under them and the host's knowledge over them, and remembers what a call
showed. Standard library only; the host keeps keys and builds
its own clients.
"""

from __future__ import annotations

from .catalog import CatalogEntry, ModelCatalog
from .errors import BadRegistry, ListingFailed, LlmRegistryError, UnknownProvider
from .model import (
    APIS,
    TOOLS,
    Api,
    ModelInfo,
    ModelRow,
    ModelSource,
    Provider,
    ProviderRow,
    Sees,
    Tools,
    Word,
    model_from,
    word,
)
from .registry import ModelRegistry, ProviderRegistry
from .sources import (
    ANTHROPIC_VERSION,
    AnthropicModels,
    LayeredModels,
    OpenAICompatibleModels,
    StaticModels,
    fetch_json,
    merge,
    source_for,
)

__all__ = [
    "ANTHROPIC_VERSION",
    "APIS",
    "TOOLS",
    "AnthropicModels",
    "Api",
    "BadRegistry",
    "CatalogEntry",
    "LayeredModels",
    "ListingFailed",
    "LlmRegistryError",
    "ModelCatalog",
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
    "Word",
    "fetch_json",
    "merge",
    "model_from",
    "source_for",
    "word",
]
