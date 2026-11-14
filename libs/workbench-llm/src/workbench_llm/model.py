"""What a provider and a model are, and the one interface every model source answers through."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol, TypedDict, cast

Tools = Literal["yes", "no", "unknown"]
TOOLS: tuple[Tools, ...] = ("yes", "no", "unknown")
# Whether a model sees images: the same three words.
Sees = Tools

# Model ids that name a model which sees images, as their makers name them; a guess, for a model
# nobody said anything of. A host's ``sees`` word wins.
SEEING = re.compile(
    r"gpt-4o|gpt-4\.1|gpt-5|(^|/)o[34](-|$)|claude|gemini|vision|-vl|vl-|llava|pixtral|gemma-?3|"
    r"minicpm-v|moondream|bakllava|qwen2\.5vl|qwen3-vl|mistral-(medium|small)-3|grok-.*-vision",
    re.IGNORECASE,
)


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
    """One model a provider offers: its id (what a request names), a label to show, whether it
    calls tools (``unknown`` until a source says or a call shows), and whether it ``sees``
    images (``unknown`` until someone says; :attr:`seeing` then guesses by its id)."""

    id: str
    label: str = ""
    tools: Tools = "unknown"
    sees: Sees = "unknown"

    def __post_init__(self) -> None:
        if self.tools not in TOOLS:
            raise ValueError(f"tools must be one of {TOOLS}, not {self.tools!r}")
        if self.sees not in TOOLS:
            raise ValueError(f"sees must be one of {TOOLS}, not {self.sees!r}")

    @property
    def seeing(self) -> bool:
        """Whether to send it images: as said, else as its id suggests."""
        if self.sees != "unknown":
            return self.sees == "yes"
        return SEEING.search(self.id) is not None

    def over(self, under: ModelInfo) -> ModelInfo:
        """This model's words laid over ``under``'s: a label, a known ``tools`` or ``sees`` wins."""
        return replace(
            under,
            label=self.label or under.label,
            tools=self.tools if self.tools != "unknown" else under.tools,
            sees=self.sees if self.sees != "unknown" else under.sees,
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
    """A model a host keeps as ``{id: {label?, tools?, sees?}}`` (a settings file's), read
    leniently: a word that is not what it should be is left out."""
    said: Mapping[str, object] = (
        cast("Mapping[str, object]", words) if isinstance(words, Mapping) else {}
    )
    label = said.get("label")
    tools = said.get("tools")
    return ModelInfo(
        id=model_id,
        label=label if isinstance(label, str) else "",
        tools=_tools(tools),
        sees=_tools(said.get("sees")),
    )


def _tools(value: object) -> Tools:
    for tools in TOOLS:
        if value == tools:
            return tools
    return "unknown"
