"""What a provider and a model are, and the one interface every model source answers through."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol

Tools = Literal["yes", "no", "unknown"]
TOOLS: tuple[Tools, ...] = ("yes", "no", "unknown")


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

    def described(self) -> dict:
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

    def described(self) -> dict:
        """The provider as a host's settings page draws it (no source: that is the host's)."""
        return {
            "id": self.id,
            "label": self.label,
            "base_url": self.base_url,
            "default_model": self.default_model,
            "needs_key": self.needs_key,
        }


def model_from(model_id: str, words: Mapping[str, object] | None) -> ModelInfo:
    """A model a host keeps as ``{id: {label?, tools?}}`` (a settings file's), read leniently: a
    word that is not what it should be is left out."""
    words = words if isinstance(words, Mapping) else {}
    label = words.get("label")
    tools = words.get("tools")
    return ModelInfo(
        id=model_id,
        label=label if isinstance(label, str) else "",
        tools=tools if tools in TOOLS else "unknown",  # type: ignore[arg-type] -- checked
    )
