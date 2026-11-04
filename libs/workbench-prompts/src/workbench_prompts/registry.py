"""Every prompt a host has, checked once when it is listed.

The registry is the one list: a render goes through it, a change to a text is checked against it
(``check``), and the override layers a host keeps are read through it (``state``), so a file
edited by hand cannot edit what is locked, name what is not there or break a template.

Checked once, at listing: no key twice; a variant has its prompt, with the same kind and the same
variables; a body uses exactly the variables declared; every prompt renders with its samples.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from .errors import BadRegistry, LockedPrompt, PromptError, UnknownPrompt
from .loader import load_directory, load_package
from .model import PromptSpec, split_key
from .state import PromptState
from .template import check_text, render_text


def _check_spec(spec: PromptSpec) -> None:
    where = spec.source or spec.key
    try:
        check_text(spec, spec.body, exact=True)
        render_text(spec, spec.body, spec.samples())
    except PromptError as e:
        raise BadRegistry(f"{where}: {e}", spec.key) from None


def _check_variant(base: PromptSpec, variant: PromptSpec) -> None:
    where = variant.source or variant.key
    if variant.kind != base.kind:
        raise BadRegistry(f"{where}: a variant is the same kind as {base.id}", variant.key)
    if variant.editable != base.editable:
        raise BadRegistry(f"{where}: a variant is as editable as {base.id}", variant.key)
    shape = sorted((v.name, v.type, v.required) for v in variant.vars)
    if shape != sorted((v.name, v.type, v.required) for v in base.vars):
        raise BadRegistry(f"{where}: a variant takes the variables {base.id} takes", variant.key)


class Registry:
    """The prompts and their variants, in the order the host lists them."""

    def __init__(self, specs: Iterable[PromptSpec]) -> None:
        self._specs: dict[str, PromptSpec] = {}
        for spec in specs:
            if spec.key in self._specs:
                raise BadRegistry(f"{spec.key} is listed twice", spec.key)
            self._specs[spec.key] = spec
        for spec in self._specs.values():
            if spec.variant is not None:
                base = self._specs.get(spec.id)
                if base is None:
                    raise BadRegistry(f"{spec.key} is a variant of {spec.id}, which is not listed")
                _check_variant(base, spec)
            _check_spec(spec)

    @classmethod
    def from_package(cls, package: str) -> Registry:
        """The prompts shipped as files in ``package`` (``importlib.resources``)."""
        return cls(load_package(package))

    @classmethod
    def from_directory(cls, path: str | Path) -> Registry:
        return cls(load_directory(path))

    def __iter__(self) -> Iterator[PromptSpec]:
        """Every prompt and every variant."""
        return iter(self._specs.values())

    def __len__(self) -> int:
        return len(self._specs)

    def __contains__(self, key: object) -> bool:
        """Whether ``key`` (an id or ``id@variant``) is listed."""
        return key in self._specs

    def ids(self) -> list[str]:
        """The prompts' ids, variants apart."""
        return [spec.id for spec in self._specs.values() if spec.variant is None]

    def variants(self, prompt_id: str) -> list[str]:
        """The variants a prompt has a default text for."""
        self.get(prompt_id)
        return [s.variant for s in self._specs.values() if s.id == prompt_id and s.variant]

    def get(self, prompt_id: str, variant: str | None = None) -> PromptSpec:
        """The prompt, or exactly that variant of it."""
        key = f"{prompt_id}@{variant}" if variant else prompt_id
        try:
            return self._specs[key]
        except KeyError:
            raise UnknownPrompt(key) from None

    def resolve(self, prompt_id: str, variant: str | None = None) -> PromptSpec:
        """The variant when it is listed, else the prompt itself."""
        if variant and f"{prompt_id}@{variant}" in self._specs:
            return self._specs[f"{prompt_id}@{variant}"]
        return self.get(prompt_id)

    def render(self, prompt_id: str, /, variant: str | None = None, **values: object) -> str:
        """The default text (the variant's, when it has one) with ``values`` put in."""
        spec = self.resolve(prompt_id, variant)
        return render_text(spec, spec.body, values)

    def check(self, changes: Mapping[str, object]) -> dict[str, str | None]:
        """``changes`` (``{id or id@variant: text, or None to go back}``) as they may be kept,
        or the first thing wrong with them.

        The prompt must be listed and editable; a variant it has no default for may be given.
        A text must be a template that uses only the prompt's variables and all its required
        ones.
        """
        checked: dict[str, str | None] = {}
        for key, text in changes.items():
            prompt_id, variant = split_key(key)
            spec = self.get(prompt_id)
            if not spec.editable:
                raise LockedPrompt(key)
            if text is not None:
                text = check_text(self.resolve(prompt_id, variant), text)
            checked[key] = text
        return checked

    def state(self, *layers: Mapping[str, object] | None) -> PromptState:
        """The prompts with ``layers`` of overrides over the defaults, the last one on top.

        Each layer is what a host keeps (a user's settings, a project's file): ``{id or
        id@variant: text}``, read as it is. A key not listed, a text that does not check and a
        locked prompt's are ignored (and kept, see ``PromptState.overrides_after``).
        """
        return PromptState(self, [dict(layer or {}) for layer in layers])
