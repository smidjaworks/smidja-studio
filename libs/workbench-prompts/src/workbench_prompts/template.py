"""A prompt's text is a ``string.Template``: ``$name`` or ``${name}`` for a variable, ``$$`` for a
dollar sign. Braces mean nothing, so a JSON example in a prompt needs no escaping.

A default text uses exactly the variables its prompt declares; a changed text may use fewer, but
never one it does not declare and never leave out a required one.
"""

from __future__ import annotations

from collections.abc import Mapping
from string import Template
from typing import cast

from .errors import BadTemplate, BadValue, MissingVariable, UnknownVariable
from .model import PromptSpec, Var


def identifiers(spec: PromptSpec, text: object) -> set[str]:
    """The variables ``text`` uses, or ``BadTemplate`` when it is not a template."""
    if not isinstance(text, str):
        raise BadTemplate(f"{spec.key} must be text", spec.key)
    template = Template(text)
    if not template.is_valid():
        raise BadTemplate(
            f"{spec.key}: a $ is neither $name, ${{name}} nor $$ (write $$ for a dollar sign)",
            spec.key,
        )
    return set(template.get_identifiers())


def check_text(spec: PromptSpec, text: object, *, exact: bool = False) -> str:
    """``text`` as a text for ``spec``, or the first thing wrong with it.

    ``exact`` (a default) asks for every declared variable; otherwise only the required ones.
    """
    used = identifiers(spec, text)
    for name in sorted(used):
        if spec.var(name) is None:
            raise UnknownVariable(spec.key, name)
    for var in spec.vars:
        if var.name not in used and (exact or var.required):
            raise MissingVariable(spec.key, var.name)
    return text  # type: ignore[return-value] -- identifiers() has checked it is a str


def value_text(spec: PromptSpec, var: Var, value: object) -> str:
    """What ``value`` puts in the text, or ``BadValue`` when it is not of the variable's type."""
    if var.type == "str" and isinstance(value, str):
        return value
    if var.type == "int" and isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if var.type == "list" and isinstance(value, list | tuple):
        items = list(cast("list[object] | tuple[object, ...]", value))
        texts = [item for item in items if isinstance(item, str)]
        if len(texts) == len(items):
            return var.separator.join(texts)
    wanted = {"str": "text", "int": "a whole number", "list": "a list of texts"}[var.type]
    raise BadValue(spec.key, var.name, wanted)


def render_text(spec: PromptSpec, text: str, values: Mapping[str, object]) -> str:
    """``text`` with ``values`` put in. Every value must be declared and of its type; a
    required variable must be given, one that is not may be left out (it is then empty)."""
    for name in values:
        if spec.var(name) is None:
            raise UnknownVariable(spec.key, name)
    filled: dict[str, str] = {}
    for var in spec.vars:
        if var.name in values:
            filled[var.name] = value_text(spec, var, values[var.name])
        elif var.required:
            raise MissingVariable(spec.key, var.name)
        else:
            filled[var.name] = ""
    return Template(text).substitute(filled)
