"""The prompts' texts as a host's override layers set them over the defaults.

A host may keep any number of layers (a user's settings, then a project's file), each a plain
``{id or id@variant: text}``; a later layer wins over an earlier one. A text is looked up in this
order, the first that is there and checks winning: the variant in the layers (last first), the
variant's default, the prompt in the layers, the prompt's default. A locked prompt is always its
default.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .errors import PromptError
from .model import PromptRow, split_key
from .template import check_text, render_text

if TYPE_CHECKING:
    from .model import PromptSpec
    from .registry import Registry


class PromptStateRow(PromptRow):
    """A prompt's row with its text now, its default, and whether it is edited."""

    text: str
    default: str
    edited: bool


class PromptState:
    """The registry's prompts with the texts its override layers hold."""

    def __init__(self, registry: Registry, layers: list[dict[str, object]]) -> None:
        self.registry = registry
        # Kept whole, junk and all: what the host wrote is written back as it was.
        self.layers = layers

    def _usable(self, spec: PromptSpec, text: object) -> bool:
        if not spec.editable or text is None:
            return False
        try:
            check_text(spec, text)
        except PromptError:
            return False
        return True

    def _keys(self, prompt_id: str, variant: str | None) -> list[str]:
        return [f"{prompt_id}@{variant}", prompt_id] if variant else [prompt_id]

    def _text_in(self, layers: list[dict[str, object]], prompt_id: str, variant: str | None) -> str:
        for key in self._keys(prompt_id, variant):
            spec = self.registry.resolve(*split_key(key))
            for layer in reversed(layers):
                if key in layer and self._usable(spec, layer[key]):
                    return layer[key]  # type: ignore[return-value] -- _usable checked it
            if key in self.registry:
                return self.registry.get(*split_key(key)).body
        return self.registry.get(prompt_id).body  # unreachable: the base is always listed

    def text(self, prompt_id: str, variant: str | None = None) -> str:
        """The text a render uses: overridden, or the default."""
        return self._text_in(self.layers, prompt_id, variant)

    def render(self, prompt_id: str, /, variant: str | None = None, **values: object) -> str:
        return render_text(
            self.registry.resolve(prompt_id, variant), self.text(prompt_id, variant), values
        )

    def is_edited(self, prompt_id: str, variant: str | None = None) -> bool:
        """Whether a layer changes the text from the default it would otherwise be."""
        return self.text(prompt_id, variant) != self.registry.resolve(prompt_id, variant).body

    def overrides_after(self, changes: Mapping[str, object]) -> dict[str, object]:
        """The top layer to keep once ``changes`` are made: only what differs from the layers
        under it and the defaults.

        ``changes`` are checked first (``Registry.check``); ``None`` takes a text back. A key the
        registry does not list is kept as it was, so a prompt a newer version added keeps its
        text; a listed one's junk (a locked prompt's, a text that does not check) is dropped.
        """
        checked = self.registry.check(changes)
        top = self.layers[-1] if self.layers else {}
        under = self.layers[:-1]
        kept: dict[str, object] = {}
        for key in [*top, *(k for k in checked if k not in top)]:
            prompt_id, variant = split_key(key)
            if prompt_id not in self.registry:
                kept[key] = top[key]
                continue
            text = checked[key] if key in checked else top[key]
            spec = self.registry.resolve(prompt_id, variant)
            if self._usable(spec, text) and text != self._text_in(under, prompt_id, variant):
                kept[key] = text
        return kept

    def describe(self) -> list[PromptStateRow]:
        """Each prompt and variant's words and rules with its text, its default and whether it is
        edited, in the registry's order: what a settings page draws a row from."""
        return [
            {
                **spec.described(),
                "text": self.text(spec.id, spec.variant),
                "default": spec.body,
                "edited": self.is_edited(spec.id, spec.variant),
            }
            for spec in self.registry
        ]
