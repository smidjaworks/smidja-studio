"""Saved palettes: named colours kept for every game (canvas 2026-11-16, LA).

One file in the workbench home, ``palettes.json``, read fresh and written atomically. A palette
is ``{id, name, colours: [{hex, name?}], made_from?}``: its name is unique (without case), its
colours are ``#rrggbb`` with a name each may carry (coat, outline). Generate's palette fold picks
one or saves the colours it shows, the colour box offers them, the board's swatches save into
it, and an extract-palette file (tools/palette-extractor) is imported as one.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path, PurePath
from typing import NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Exists, Invalid, Missing
from workbench_core.jsonstore import JsonFile

MAX_PALETTES = 200
# extract-palette writes at most 256 colours; a palette holds as many.
MAX_COLOURS = 256
MAX_NAME = 60
MAX_COLOUR_NAME = 40
MAX_MADE_FROM = 200
HEX = re.compile(r"^#?([0-9a-fA-F]{6})$")


class PaletteColour(TypedDict):
    hex: str
    name: NotRequired[str]


class SavedPalette(TypedDict):
    id: str
    name: str
    colours: list[PaletteColour]
    made_from: NotRequired[str]


class ColourIn(TypedDict):
    """A colour as a body sends it: the hex, and a name or none."""

    hex: str
    name: NotRequired[str | None]


def clean_name(name: str) -> str:
    """The palette's name trimmed, or the refusal for an empty or too long one."""
    name = " ".join(name.split())
    if not name:
        raise Invalid("palettes.no_name", "name the palette")
    if len(name) > MAX_NAME:
        raise Invalid(
            "palettes.name_too_long", "a palette's name is {max} characters at most", max=MAX_NAME
        )
    return name


def clean_colours(colours: list[ColourIn]) -> list[PaletteColour]:
    """The colours as kept: lower-case ``#rrggbb``, a name only where one was given."""
    if not colours:
        raise Invalid("palettes.no_colours", "a palette needs at least one colour")
    if len(colours) > MAX_COLOURS:
        raise Invalid(
            "palettes.too_many_colours", "a palette holds {max} colours at most", max=MAX_COLOURS
        )
    kept: list[PaletteColour] = []
    for colour in colours:
        match = HEX.match(str(colour.get("hex", "")).strip())
        if not match:
            raise Invalid(
                "palettes.not_a_colour",
                "{colour} is not a colour; write it as #rrggbb",
                colour=str(colour.get("hex", "")),
            )
        one: PaletteColour = {"hex": "#" + match.group(1).lower()}
        name = " ".join(str(colour.get("name") or "").split())
        if len(name) > MAX_COLOUR_NAME:
            raise Invalid(
                "palettes.colour_name_too_long",
                "a colour's name is {max} characters at most",
                max=MAX_COLOUR_NAME,
            )
        if name:
            one["name"] = name
        kept.append(one)
    return kept


def _valid(entry: object) -> bool:
    """Whether a row of the file is a palette (a hand-edited file may hold anything)."""
    if not isinstance(entry, dict):
        return False
    held = cast("dict[str, object]", entry)
    colours = held.get("colours")
    return (
        isinstance(held.get("id"), str)
        and isinstance(held.get("name"), str)
        and isinstance(colours, list)
        and all(isinstance(c, dict) and isinstance(c.get("hex"), str) for c in colours)
    )


def _key(name: str) -> str:
    return name.casefold()


class SavedPalettes:
    """The saved palettes, in ``<home>/palettes.json``."""

    def __init__(self, path: Path) -> None:
        self.file = JsonFile(Path(path))
        self.path = self.file.path

    def _rows(self, data: dict[str, object]) -> list[SavedPalette]:
        rows = data.get("palettes")
        if not isinstance(rows, list):
            return []
        return [cast("SavedPalette", row) for row in rows if _valid(row)]

    def palettes(self) -> list[SavedPalette]:
        """Every palette, by name; a missing file is none."""
        try:
            rows = self._rows(self.file.read())
        except OSError:
            return []
        return sorted(rows, key=lambda row: _key(row["name"]))

    def save(
        self,
        name: str,
        colours: list[ColourIn],
        *,
        palette_id: str | None = None,
        made_from: str | None = None,
    ) -> SavedPalette:
        """A new palette, or (``palette_id``) one written over: its name and colours replaced."""
        name = clean_name(name)
        kept = clean_colours(colours)
        made = " ".join((made_from or "").split())[:MAX_MADE_FROM]
        saved: list[SavedPalette] = []

        def change(data: dict[str, object]) -> dict[str, object]:
            rows = self._rows(data)
            _refuse_taken(rows, name, palette_id)
            entry: SavedPalette = {
                "id": palette_id or uuid.uuid4().hex[:8],
                "name": name,
                "colours": kept,
            }
            if palette_id is None:
                if len(rows) >= MAX_PALETTES:
                    raise Invalid(
                        "palettes.too_many",
                        "at most {max} palettes are kept; remove one first",
                        max=MAX_PALETTES,
                    )
                if made:
                    entry["made_from"] = made
                rows.append(entry)
            else:
                at = _index(rows, palette_id)
                was = rows[at].get("made_from")
                if made or was:
                    entry["made_from"] = made or str(was)
                rows[at] = entry
            saved.append(entry)
            return {**data, "palettes": rows}

        self.file.update(change)
        return saved[0]

    def rename(self, palette_id: str, name: str) -> SavedPalette:
        name = clean_name(name)
        renamed: list[SavedPalette] = []

        def change(data: dict[str, object]) -> dict[str, object]:
            rows = self._rows(data)
            at = _index(rows, palette_id)
            _refuse_taken(rows, name, palette_id)
            rows[at] = cast("SavedPalette", {**rows[at], "name": name})
            renamed.append(rows[at])
            return {**data, "palettes": rows}

        self.file.update(change)
        return renamed[0]

    def remove(self, palette_id: str) -> None:
        def change(data: dict[str, object]) -> dict[str, object]:
            rows = self._rows(data)
            at = _index(rows, palette_id)
            return {**data, "palettes": rows[:at] + rows[at + 1 :]}

        self.file.update(change)

    def import_extracted(self, filename: str, data: bytes) -> SavedPalette:
        """An extract-palette file (tools/palette-extractor) kept as a palette: its colours in the
        file's order, named after the file's ``name`` (or the file), made a free name when taken."""
        name, colours = read_extracted(filename, data)
        taken = {_key(row["name"]) for row in self.palettes()}
        free = name
        n = 2
        while _key(free) in taken:
            free = f"{name[: MAX_NAME - 5]} ({n})"
            n += 1
        return self.save(free, colours, made_from=f"extract-palette: {PurePath(filename).name}")


def _index(rows: list[SavedPalette], palette_id: str) -> int:
    for at, row in enumerate(rows):
        if row["id"] == palette_id:
            return at
    raise Missing("palettes.missing", "no saved palette {id}", id=palette_id)


def _refuse_taken(rows: list[SavedPalette], name: str, palette_id: str | None) -> None:
    if any(_key(row["name"]) == _key(name) and row["id"] != palette_id for row in rows):
        raise Exists("palettes.name_taken", "a palette is already called {name}", name=name)


def read_extracted(filename: str, data: bytes) -> tuple[str, list[ColourIn]]:
    """The name and colours of an extract-palette file, or the refusal for one that is none."""
    try:
        parsed: object = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = None
    held = cast("dict[str, object]", parsed) if isinstance(parsed, dict) else {}
    rows = held.get("colors")
    if not isinstance(rows, list) or not rows:
        raise Invalid(
            "palettes.import_not_a_palette",
            "{name} is not a palette extract-palette wrote: it has no colors",
            name=filename,
        )
    colours: list[ColourIn] = []
    for row in cast("list[object]", rows):
        hex_ = cast("dict[str, object]", row).get("hex") if isinstance(row, dict) else None
        if not isinstance(hex_, str):
            raise Invalid(
                "palettes.import_not_a_palette",
                "{name} is not a palette extract-palette wrote: it has no colors",
                name=filename,
            )
        colours.append({"hex": hex_})
    named = held.get("name")
    name = named if isinstance(named, str) and named.strip() else PurePath(filename).stem
    return clean_name(name[:MAX_NAME] or "palette"), colours
