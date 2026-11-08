"""Reading prompts from files: one prompt a file, ``<id>.md``, its variants ``<id>@<variant>.md``.

A file is TOML front matter between two ``+++`` lines, then the body, the prompt's default text::

    +++
    id = "board.writer.system"
    kind = "system"
    target = "writer"
    title = "start a board: what the writer is"
    hint = "..."
    editable = true

    [vars.max_notes]
    type = "int"
    sample = 6
    +++
    You help someone start ... At most $max_notes notes.

The body is everything after the closing ``+++`` line, less exactly one trailing newline, so a
file ends as files do and the text is what it was in code. Folders are only for the host's
order: a file anywhere under the root is read, ``README.md`` apart.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterator
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import cast

from .errors import BadRegistry
from .model import VAR_TYPES, PromptSpec, Var, split_key

FENCE = "+++"
SUFFIX = ".md"
SKIPPED = frozenset({"README.md"})
KEYS = frozenset({"id", "kind", "target", "title", "hint", "editable", "vars"})
REQUIRED = ("id", "kind", "target", "title")
VAR_KEYS = frozenset({"type", "sample", "required", "separator"})
# A render takes the variant by this name, so no variable may have it.
RESERVED = frozenset({"variant"})
# What ``$name`` can name: string.Template's own pattern.
NAME = re.compile(r"[_a-zA-Z][_a-zA-Z0-9]*", re.ASCII)


def split_front_matter(text: str, source: str) -> tuple[str, str]:
    """``(front matter, body)`` of a prompt file."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != FENCE:
        raise BadRegistry(f"{source}: a prompt file starts with a {FENCE} line")
    for at, line in enumerate(lines[1:], start=1):
        if line.rstrip() == FENCE:
            body = "\n".join(lines[at + 1 :])
            return "\n".join(lines[1:at]), body.removesuffix("\n")
    raise BadRegistry(f"{source}: the front matter has no closing {FENCE} line")


def _var(name: str, table: object, source: str) -> Var:
    if not isinstance(table, dict):
        raise BadRegistry(f"{source}: [vars.{name}] must be a table")
    table = cast("dict[str, object]", table)
    where = f"{source}: [vars.{name}]"
    if not NAME.fullmatch(name) or name in RESERVED:
        raise BadRegistry(f"{where}: not a name a template can use")
    extra = set(table) - VAR_KEYS
    if extra:
        raise BadRegistry(f"{where} has keys it does not know: {', '.join(sorted(extra))}")
    kind = table.get("type")
    if kind not in VAR_TYPES:
        raise BadRegistry(f"{where}: type is one of {', '.join(VAR_TYPES)}")
    if "sample" not in table:
        raise BadRegistry(f"{where} needs a sample")
    separator = table.get("separator", "")
    if not isinstance(separator, str):
        raise BadRegistry(f"{where}: a separator is text")
    if kind == "list" and "separator" not in table:
        raise BadRegistry(f"{where}: a list says what joins its items (separator)")
    if kind != "list" and "separator" in table:
        raise BadRegistry(f"{where}: only a list has a separator")
    required = table.get("required", True)
    if not isinstance(required, bool):
        raise BadRegistry(f"{where}: required is true or false")
    sample = table["sample"]
    return Var(
        name,
        str(kind),
        tuple(cast("list[object]", sample)) if isinstance(sample, list) else sample,
        required,
        separator,
    )


def _text(front: dict[str, object], key: str, source: str, default: str | None = None) -> str:
    value = front.get(key, default)
    if not isinstance(value, str) or (key in REQUIRED and not value.strip()):
        raise BadRegistry(f"{source}: {key} must be text" + (" and not empty" * (key in REQUIRED)))
    return value


def parse(text: str, source: str, variant: str | None = None) -> PromptSpec:
    """The prompt a file holds; ``variant`` comes from the file's name, not its front matter."""
    raw, body = split_front_matter(text, source)
    try:
        front = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as e:
        raise BadRegistry(f"{source}: the front matter is not TOML: {e}") from None
    extra = set(front) - KEYS
    if extra:
        raise BadRegistry(
            f"{source}: front matter keys it does not know: {', '.join(sorted(extra))}"
        )
    editable = front.get("editable", True)
    if not isinstance(editable, bool):
        raise BadRegistry(f"{source}: editable is true or false")
    tables = front.get("vars", {})
    if not isinstance(tables, dict):
        raise BadRegistry(f"{source}: vars is a table of [vars.<name>] tables")
    return PromptSpec(
        id=_text(front, "id", source),
        kind=_text(front, "kind", source),
        target=_text(front, "target", source),
        title=_text(front, "title", source),
        body=body,
        hint=_text(front, "hint", source, ""),
        editable=editable,
        vars=tuple(
            _var(str(name), table, source)
            for name, table in cast("dict[object, object]", tables).items()
        ),
        variant=variant,
        source=source,
    )


def _files(root: Traversable, prefix: str = "") -> Iterator[tuple[str, Traversable]]:
    """``(path under root, file)`` for every prompt file, in path order."""
    for entry in sorted(root.iterdir(), key=lambda e: e.name):
        path = f"{prefix}{entry.name}"
        if entry.is_dir():
            yield from _files(entry, f"{path}/")
        elif entry.name.endswith(SUFFIX) and entry.name not in SKIPPED:
            yield path, entry


def load(root: Traversable, label: str = "") -> list[PromptSpec]:
    """Every prompt under ``root``; each file's name must be its id (and variant)."""
    specs: list[PromptSpec] = []
    for path, file in _files(root):
        source = f"{label}/{path}" if label else path
        key = file.name.removesuffix(SUFFIX)
        prompt_id, variant = split_key(key)
        spec = parse(file.read_text(encoding="utf-8"), source, variant)
        if spec.id != prompt_id or "@" in (variant or ""):
            raise BadRegistry(
                f"{source}: the file of {spec.id!r} is {spec.id}.md or {spec.id}@<variant>.md"
            )
        specs.append(spec)
    return specs


def load_package(package: str) -> list[PromptSpec]:
    """The prompts a package ships, read through ``importlib.resources`` (works from a wheel)."""
    return load(resources.files(package), package)


def load_directory(path: str | Path) -> list[PromptSpec]:
    folder = Path(path)
    if not folder.is_dir():
        raise BadRegistry(f"{folder} is not a folder")
    return load(folder, str(folder))
