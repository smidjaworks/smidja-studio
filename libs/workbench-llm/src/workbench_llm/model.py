"""What a provider and a model are, and the one interface every model source answers through."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol, TypedDict, cast

Tools = Literal["yes", "no", "unknown"]
TOOLS: tuple[Tools, ...] = ("yes", "no", "unknown")
# Whether a model sees images, takes a temperature, or thinks before it answers: the same three
# words.
Sees = Tools
Word = Tools

# The wire format a provider speaks: OpenAI's chat completions (and every server that copies it),
# or Anthropic's messages. The host builds a client for each.
Api = Literal["openai", "anthropic"]
APIS: tuple[Api, ...] = ("openai", "anthropic")


class ModelRow(TypedDict):
    """A model as a host's page draws it: what it is called and what it can do."""

    id: str
    label: str
    tools: Tools
    sees: Sees
    temperature: Word
    thinking: Word
    context: int | None
    max_output: int | None


class ProviderRow(TypedDict):
    """A provider as a host's settings page draws it."""

    id: str
    label: str
    api: Api
    base_url: str
    default_model: str
    needs_key: bool
    takes_key: bool


@dataclass(frozen=True)
class ModelInfo:
    """One model a provider offers: its id (what a request names), a label to show, and what it
    can do, each ``unknown`` until a source, a catalog, a call or a person says:

    - ``tools``: whether it calls tools;
    - ``sees``: whether it takes images;
    - ``temperature``: whether it takes sampling settings (current Claude models refuse them);
    - ``thinking``: whether it reasons before it answers;
    - ``context`` and ``max_output``: its window and longest answer, in tokens, when known.
    """

    id: str
    label: str = ""
    tools: Tools = "unknown"
    sees: Sees = "unknown"
    temperature: Word = "unknown"
    thinking: Word = "unknown"
    context: int | None = None
    max_output: int | None = None

    def __post_init__(self) -> None:
        for name in ("tools", "sees", "temperature", "thinking"):
            value = getattr(self, name)
            if value not in TOOLS:
                raise ValueError(f"{name} must be one of {TOOLS}, not {value!r}")

    @property
    def seeing(self) -> bool:
        """Whether to send it images: only when someone said it sees them."""
        return self.sees == "yes"

    @property
    def sampling(self) -> bool:
        """Whether to send it a temperature: unless someone said it refuses one."""
        return self.temperature != "no"

    def over(self, under: ModelInfo) -> ModelInfo:
        """This model's words laid over ``under``'s: a label, a known word or a number wins."""
        return replace(
            under,
            label=self.label or under.label,
            tools=_known(self.tools, under.tools),
            sees=_known(self.sees, under.sees),
            temperature=_known(self.temperature, under.temperature),
            thinking=_known(self.thinking, under.thinking),
            context=self.context if self.context is not None else under.context,
            max_output=self.max_output if self.max_output is not None else under.max_output,
        )

    def described(self) -> ModelRow:
        return {
            "id": self.id,
            "label": self.label or self.id,
            "tools": self.tools,
            "sees": self.sees,
            "temperature": self.temperature,
            "thinking": self.thinking,
            "context": self.context,
            "max_output": self.max_output,
        }


def _known(over: Word, under: Word) -> Word:
    return over if over != "unknown" else under


class ModelSource(Protocol):
    """Where a provider's models come from: asked with the provider, the base URL to use and its
    key (``None`` when it has none); raises ``ListingFailed`` when it cannot answer."""

    def models(self, provider: Provider, base_url: str, key: str | None) -> list[ModelInfo]: ...


@dataclass(frozen=True)
class Provider:
    """A preset: the API it speaks, a base URL, a sensible default model, whether a key is wanted
    (``needs_key``) or only may be given one (``takes_key``: an address of the person's own, which
    may ask for one), and where its models are listed from (by its API when none is given)."""

    id: str
    label: str
    base_url: str = ""
    default_model: str = ""
    needs_key: bool = False
    models: ModelSource | None = field(default=None, compare=False, repr=False)
    api: Api = "openai"
    takes_key: bool = False

    def __post_init__(self) -> None:
        if self.api not in APIS:
            raise ValueError(f"api must be one of {APIS}, not {self.api!r}")

    def described(self) -> ProviderRow:
        """The provider as a host's settings page draws it (no source: that is the host's)."""
        return {
            "id": self.id,
            "label": self.label,
            "api": self.api,
            "base_url": self.base_url,
            "default_model": self.default_model,
            "needs_key": self.needs_key,
            "takes_key": self.takes_key,
        }


def model_from(model_id: str, words: object) -> ModelInfo:
    """A model a host keeps as ``{id: {label?, tools?, sees?, temperature?, thinking?, context?,
    max_output?}}`` (a settings file's, a catalog's), read leniently: a word that is not what it
    should be is left out."""
    said: Mapping[str, object] = (
        cast("Mapping[str, object]", words) if isinstance(words, Mapping) else {}
    )
    label = said.get("label")
    return ModelInfo(
        id=model_id,
        label=label if isinstance(label, str) else "",
        tools=word(said.get("tools")),
        sees=word(said.get("sees")),
        temperature=word(said.get("temperature")),
        thinking=word(said.get("thinking")),
        context=_count(said.get("context")),
        max_output=_count(said.get("max_output")),
    )


def word(value: object) -> Word:
    """``yes``, ``no`` or ``unknown``, from whatever was said."""
    for known in TOOLS:
        if value == known:
            return known
    return "unknown"


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None
