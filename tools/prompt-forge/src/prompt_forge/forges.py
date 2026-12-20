"""Forges: the per-model prompt translators prompt-forge writes for.

A forge is one Markdown file: TOML front matter between ``+++`` lines, then the contract, the
model's formatting rules in plain words::

    +++
    id = "qwen"
    name = "Qwen image"
    description = "1-3 sentence prompts for the local open-weight Qwen image family"
    kind = "image"
    +++
    # Qwen image output contract
    ...

``kind`` is ``image``, ``video`` or ``song``: a song's variations are a caption and lyrics, and
its contract brings its own method and axes. Three forges come built in (``resources/``); more
are read from a file or a folder of ``.md`` files (``load_forges``). Only this format is read: a
skill's ``SKILL.md`` is written for an agent with tools and is not a forge.

A forge only ever says how a prompt is formatted. How the reply is shaped (the JSON every batch
answers in) stays in ``system.py`` and goes after the forge's text, so a forge cannot replace it.
"""

from __future__ import annotations

import functools
import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

KINDS = ("image", "video", "song")
# The longest contract a forge may carry, in bytes of UTF-8: ten times the built-in ones, and
# still a small part of a model's context.
MAX_CONTRACT_BYTES = 32 * 1024
# An id names a forge on the command line, in a file name and in a URL.
_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
# The system prompt's other pieces (``system.PARTS``): a forge may not take their names.
RESERVED_IDS = frozenset({"method", "variation-axes"})
_FIELDS = ("id", "name", "description", "kind")
_FENCE = "+++"
_BUILTIN_FILES = ("qwen.md", "h3.md", "music.md")


class ForgeError(ValueError):
    """A forge prompt-forge cannot read, or cannot add to the ones it has.

    ``ForgeError("forge.unknown_kind", "{where}'s kind must be ...", where=..., kind=...)``: a
    ``ValueError`` that also carries a stable ``code``, the sentence's ``template`` and its
    ``params``, so a caller that says its refusals in its own words (asset-workbench) keeps them.
    """

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)


@dataclass(frozen=True)
class Forge:
    """One translator: who it writes for and the rules it writes by.

    ``path`` is the file it was read from; a built-in forge has none.
    """

    id: str
    name: str
    description: str
    kind: str
    contract: str
    path: Path | None = None

    @property
    def builtin(self) -> bool:
        return self.path is None

    @property
    def song(self) -> bool:
        """Whether its variations are a caption and lyrics rather than one prompt."""
        return self.kind == "song"


def _front_matter(text: str, where: str) -> tuple[str, str]:
    """The front matter's TOML and the body after it."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != _FENCE:
        raise ForgeError(
            "forge.no_front_matter",
            "{where} does not open with front matter between +++ lines",
            where=where,
        )
    for at, line in enumerate(lines[1:], start=1):
        if line.strip() == _FENCE:
            return "\n".join(lines[1:at]), "\n".join(lines[at + 1 :])
    raise ForgeError(
        "forge.no_front_matter",
        "{where} does not open with front matter between +++ lines",
        where=where,
    )


def _fields(toml: str, where: str) -> dict[str, str]:
    try:
        data = tomllib.loads(toml)
    except tomllib.TOMLDecodeError as error:
        raise ForgeError(
            "forge.bad_front_matter",
            "{where}'s front matter is not TOML: {error}",
            where=where,
            error=str(error),
        ) from None
    fields: dict[str, str] = {}
    for field in _FIELDS:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ForgeError(
                "forge.missing_field", "{where} has no {field}", where=where, field=field
            )
        if not isinstance(value, str):
            raise ForgeError(
                "forge.bad_field", "{where}'s {field} must be text", where=where, field=field
            )
        fields[field] = value.strip()
    return fields


def _check_id(forge_id: str, where: str) -> None:
    if not _ID.fullmatch(forge_id):
        raise ForgeError(
            "forge.bad_id",
            "{where}'s id {id} must be lower-case letters, digits, - and _, at most 40",
            where=where,
            id=forge_id,
        )
    if forge_id in RESERVED_IDS:
        raise ForgeError(
            "forge.reserved_id",
            "{where}'s id {id} is a name prompt-forge keeps",
            where=where,
            id=forge_id,
        )


def _check_contract(contract: str, where: str) -> None:
    if not contract.strip():
        raise ForgeError(
            "forge.missing_field", "{where} has no {field}", where=where, field="contract"
        )
    size = len(contract.encode("utf-8"))
    if size > MAX_CONTRACT_BYTES:
        raise ForgeError(
            "forge.too_large",
            "{where}'s contract is {kb} KB; a forge holds at most {max} KB",
            where=where,
            kb=-(-size // 1024),
            max=MAX_CONTRACT_BYTES // 1024,
        )


def parse_forge(text: str, where: str = "the forge", path: Path | None = None) -> Forge:
    """The forge ``text`` holds (``where`` names it in a refusal); raises ``ForgeError``."""
    text = text.removeprefix("﻿").replace("\r\n", "\n")
    toml, body = _front_matter(text, where)
    fields = _fields(toml, where)
    _check_id(fields["id"], where)
    if fields["kind"] not in KINDS:
        raise ForgeError(
            "forge.unknown_kind",
            "{where}'s kind must be image, video or song, not {kind}",
            where=where,
            kind=fields["kind"],
        )
    contract = body.lstrip("\n")
    _check_contract(contract, where)
    return Forge(contract=contract, path=path, **fields)


def parse_forge_bytes(data: bytes, where: str = "the forge", path: Path | None = None) -> Forge:
    """``parse_forge`` of a file's bytes, which must be UTF-8 text (a BOM is fine)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ForgeError("forge.not_text", "{where} is not UTF-8 text", where=where) from None
    return parse_forge(text, where, path)


def read_forge(path: str | Path) -> Forge:
    """The forge in the file ``path``; raises ``ForgeError`` (or the ``OSError`` reading it)."""
    path = Path(path)
    return parse_forge_bytes(path.read_bytes(), path.name, path)


@functools.cache
def builtin_forges() -> tuple[Forge, ...]:
    """The forges prompt-forge comes with: qwen, h3 and music."""
    files = resources.files("prompt_forge.resources")
    return tuple(
        parse_forge(files.joinpath(name).read_text(encoding="utf-8"), name)
        for name in _BUILTIN_FILES
    )


def forge_files(path: str | Path) -> list[Path]:
    """The forge files ``path`` names: itself, or a folder's ``.md`` files by name."""
    path = Path(path)
    if path.is_dir():
        found = (p for p in path.iterdir() if p.suffix.lower() == ".md" and p.is_file())
        return sorted(found, key=lambda p: p.name)
    return [path]


def gathered(forges: Iterable[Forge]) -> dict[str, Forge]:
    """``forges`` by id, in order; raises ``ForgeError`` when two share one."""
    by_id: dict[str, Forge] = {}
    for forge in forges:
        if forge.id in by_id:
            raise ForgeError(
                "forge.duplicate",
                "{id} is a forge already ({where})",
                id=forge.id,
                where=_where(by_id[forge.id]),
            )
        by_id[forge.id] = forge
    return by_id


def load_forges(*paths: str | Path) -> dict[str, Forge]:
    """The built-in forges and those in ``paths`` (each a forge file or a folder of them), by id.

    Raises ``ForgeError`` for a file that is no forge or an id given twice, and ``OSError``
    for a path that cannot be read.
    """
    read = [read_forge(file) for path in paths for file in forge_files(path)]
    return gathered([*builtin_forges(), *read])


def resolve(target: str | Forge, forges: Mapping[str, Forge] | None = None) -> Forge:
    """``target`` itself, or the forge of that id in ``forges`` (the built-in ones when None)."""
    if isinstance(target, Forge):
        return target
    known = forges if forges is not None else gathered(builtin_forges())
    if target not in known:
        raise ForgeError(
            "forge.unknown",
            "target_model must be one of {known}, not {id}",
            known=", ".join(sorted(known)),
            id=repr(target),
        )
    return known[target]


def _where(forge: Forge) -> str:
    return "built in" if forge.path is None else forge.path.name
