"""One prompt: its id, what it is, the variables it takes, and its default text.

``kind`` (what the piece is: a system message, a reply contract, a fragment) and ``target``
(what reads it: a text model, an image model) are the host's words; the library never reads
them. ``variant`` names a version of the same prompt for one case (a model, a mode); the host
names its variants, and a render asks for one and gets the prompt itself when there is none.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, TypedDict, cast

# The types a variable can have, and the Python values each takes.
VAR_TYPES = ("str", "int", "list")


class VarRow(TypedDict):
    """A variable as a host sends it to its page."""

    name: str
    type: str
    sample: object
    required: bool
    separator: str


class PromptRow(TypedDict):
    """A prompt's own words and rules as a host sends them to its page."""

    id: str
    variant: str | None
    key: str
    kind: str
    target: str
    title: str
    hint: str
    editable: bool
    vars: list[VarRow]


@dataclass(frozen=True)
class Var:
    """A variable a prompt's text uses as ``$name``."""

    name: str
    type: str
    # A value that shows what goes in; every prompt renders with its samples at load.
    sample: object
    # A change to the text may leave out a variable that is not required.
    required: bool = True
    # What a ``list`` variable's items are joined with.
    separator: str = ""

    def described(self) -> VarRow:
        sample = self.sample
        if isinstance(sample, list | tuple):
            sample = list(cast("list[object] | tuple[object, ...]", sample))
        return {
            "name": self.name,
            "type": self.type,
            "sample": sample,
            "required": self.required,
            "separator": self.separator,
        }


@dataclass(frozen=True)
class PromptSpec:
    id: str
    kind: str
    target: str
    title: str
    # The default text, a ``string.Template``.
    body: str
    hint: str = ""
    # False for a piece the host's code depends on word for word (a JSON reply contract).
    editable: bool = True
    vars: tuple[Var, ...] = ()
    variant: str | None = None
    # Where it was read from, for a message; empty for a prompt made in code.
    source: str = field(default="", compare=False)

    @property
    def key(self) -> str:
        """``id``, or ``id@variant``: how a file is named and an override is keyed."""
        return f"{self.id}@{self.variant}" if self.variant else self.id

    def var(self, name: str) -> Var | None:
        return next((v for v in self.vars if v.name == name), None)

    def samples(self) -> dict[str, object]:
        return {v.name: v.sample for v in self.vars}

    def described(self) -> PromptRow:
        """The prompt's own words and rules, as a host sends them to its page."""
        return {
            "id": self.id,
            "variant": self.variant,
            "key": self.key,
            "kind": self.kind,
            "target": self.target,
            "title": self.title,
            "hint": self.hint,
            "editable": self.editable,
            "vars": [v.described() for v in self.vars],
        }


def split_key(key: str) -> tuple[str, str | None]:
    """``"a.b@qwen"`` -> ``("a.b", "qwen")``; ``"a.b"`` -> ``("a.b", None)``."""
    prompt_id, _, variant = key.partition("@")
    return prompt_id, variant or None


class Render(Protocol):
    """What renders a prompt: ``Registry.render``, ``PromptState.render``, or a host's fake.

    A host hands this to the code that builds messages, as it hands it a model client.
    """

    def __call__(self, prompt_id: str, /, variant: str | None = None, **values: object) -> str: ...
