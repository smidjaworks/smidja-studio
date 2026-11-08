"""What a provider and a model are, and the one interface every model source answers through."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol, TypedDict, cast

Tools = Literal["yes", "no", "unknown"]
TOOLS: tuple[Tools, ...] = ("yes", "no", "unknown")


class ModelRow(TypedDict):
    """A model as a host's page draws it."""

    id: str
    label: str
    tools: Tools


class ProviderRow(TypedDict):
    """A provider as a host's settings page draws it."""

    id: str
    label: str
    base_url: str
    default_model: str
    needs_key: bool


@dataclass(frozen=True)
class ModelInfo:
    """One model a provider offers: its id (what a request names), a label to show, and whether
    it calls tools (``unknown`` until a source says or a call shows)."""

    id: str
    label: str = ""
    tools: Tools = "unknown"

    def __post_init__(self) -> None:
        if self.tools not in TOOLS:
            raise ValueError(f"tools must be one of {TOOLS}, not {self.tools!r}")

    def over(self, under: ModelInfo) -> ModelInfo:
        """This model's words laid over ``under``'s: a label or a known ``tools`` wins."""
        return replace(
            under,
            label=self.label or under.label,
            tools=self.tools if self.tools != "unknown" else under.tools,
        )

    def described(self) -> ModelRow:
        return {"id": self.id, "label": self.label or self.id, "tools": self.tools}


class ModelSource(Protocol):
    """Where a provider's models come from: asked with the provider, the base URL to use and its
    key (``None`` when it has none); raises ``ListingFailed`` when it cannot answer."""

    def models(self, provider: Provider, base_url: str, key: str | None) -> list[ModelInfo]: ...


@dataclass(frozen=True)
class Provider:
    """A preset over the same OpenAI-compatible client: a base URL, a sensible default model,
    whether a key is wanted, and where its models are listed from."""

    id: str
    label: str
    base_url: str = ""
    default_model: str = ""
    needs_key: bool = False
    models: ModelSource | None = field(default=None, compare=False, repr=False)

    def described(self) -> ProviderRow:
        """The provider as a host's settings page draws it (no source: that is the host's)."""
        return {
            "id": self.id,
            "label": self.label,
            "base_url": self.base_url,
            "default_model": self.default_model,
            "needs_key": self.needs_key,
        }


def model_from(model_id: str, words: object) -> ModelInfo:
    """A model a host keeps as ``{id: {label?, tools?}}`` (a settings file's), read leniently: a
    word that is not what it should be is left out."""
    said: Mapping[str, object] = (
        cast("Mapping[str, object]", words) if isinstance(words, Mapping) else {}
    )
    label = said.get("label")
    tools = said.get("tools")
    return ModelInfo(
        id=model_id,
        label=label if isinstance(label, str) else "",
        tools=_tools(tools),
    )


def _tools(value: object) -> Tools:
    for tools in TOOLS:
        if value == tools:
            return tools
    return "unknown"
