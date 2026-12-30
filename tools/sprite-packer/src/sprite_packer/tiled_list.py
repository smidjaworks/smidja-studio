"""The list ``tiled-set`` works from: one JSON file, kept by a game, that says which grounds, things
and types Tiled is to have for its levels.

:func:`read_tiled_list` checks the whole of it, the pictures it names among it, and refuses it with
everything that is wrong (:class:`ListError`), each with its place in the list, so that nothing is
written from half a list. What is made of it is ``tiled_set.py``'s.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import cast

from PIL import Image

from export_tiled import (
    ALIGNMENTS,
    PICTURES,
    VALUE_TYPES,
    ClassType,
    Collision,
    EnumType,
    Rect,
    Value,
)

from .images import SUFFIXES, find_images
from .json_list import on_another_computer, read_json_list

COLLISIONS: tuple[Collision, ...] = ("solid", "one_way")
_COLOUR = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
# What Tiled keeps a whole number in.
_MOST_INT = 2**31 - 1
# What a file name may not hold, or be, on one system or another: workbench-fs's ``names.py``, kept
# here because a tool stands alone (see CONTRIBUTING's copies that stay).
_NOT_IN_A_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_PORTS = tuple(f"{port}{number}" for port in ("COM", "LPT") for number in range(1, 10))
_DEVICES = frozenset(("CON", "PRN", "AUX", "NUL", *_PORTS))
_MOST_BYTES = 255 - len(".tiled-project")


class ListError(ValueError):
    """The list cannot be used as it is written, for every reason in ``problems``."""

    def __init__(self, problems: Sequence[str]):
        self.problems = tuple(problems)
        many = len(self.problems)
        super().__init__(
            self.problems[0]
            if many == 1
            else "\n  ".join([f"{many} things are wrong with the list:", *self.problems])
        )


@dataclass(frozen=True)
class Ground:
    """A tile to cut out of ``picture`` at ``at``; ``place`` is where the list says so."""

    name: str
    picture: Path
    at: tuple[int, int]
    collision: Collision | None
    place: str


@dataclass(frozen=True)
class Thing:
    """A picture, or the ``rect`` of one, that is a tile where it lies. ``kind`` is None when the
    list names no class; a value of the type ``file`` is a whole path."""

    picture: Path
    size: tuple[int, int]
    rect: Rect | None
    kind: str | None
    properties: Mapping[str, Value]
    place: str

    @property
    def whole(self) -> bool:
        return self.rect is None or self.rect == (0, 0, *self.size)


@dataclass(frozen=True)
class Tileset:
    """Either ``grounds`` of the size ``tile``, for one strip, or ``things``. ``align`` is None when
    the list does not say it. ``folders`` are the ones whose pictures it takes as they come."""

    name: str
    align: str | None
    place: str
    tile: tuple[int, int] | None = None
    grounds: tuple[Ground, ...] = ()
    things: tuple[Thing, ...] = ()
    folders: tuple[Path, ...] = ()


@dataclass(frozen=True)
class TiledList:
    source: Path
    tilesets: tuple[Tileset, ...]
    project: str | None
    enums: tuple[EnumType, ...]
    types: tuple[ClassType, ...]


def read_tiled_list(path: str | Path, *, this_computer: bool = False) -> TiledList:
    """The list in the JSON file ``path``, checked. Its paths are read from where it lies. With
    ``this_computer`` a list that names another computer's share is refused before anything there is
    looked at: that would send this computer's sign-in to it, which a list from someone else must
    not decide."""
    source = Path(path)
    try:
        told = read_json_list(source)
    except ValueError as wrong:
        raise ListError([str(wrong)]) from None
    if not isinstance(told, dict):
        raise ListError(["the list must be an object, { }"])
    reader = _Reader(Path(os.path.abspath(source)).parent, this_computer=this_computer)
    made = reader.whole_list(source, cast("dict[str, object]", told))
    if reader.problems:
        raise ListError(reader.problems)
    return made


@dataclass
class _Reader:
    """Reads the parts of a list, each with its place in it. What is wrong goes into ``problems``
    and is answered with None, so that the rest is read as well."""

    folder: Path
    this_computer: bool
    problems: list[str] = field(default_factory=list[str])
    enums: dict[str, EnumType] = field(default_factory=dict[str, EnumType])
    types: dict[str, ClassType] = field(default_factory=dict[str, ClassType])
    sizes: dict[Path, tuple[int, int] | None] = field(
        default_factory=dict[Path, "tuple[int, int] | None"]
    )

    # ---- the parts -------------------------------------------------------------------------

    def whole_list(self, source: Path, told: dict[str, object]) -> TiledList:
        self.known(told, ("tilesets", "project", "enums", "types"), "the list")
        project = self.file_name(told["project"], "project") if "project" in told else None
        for at, row in enumerate(self.rows(told.get("enums", []), "enums")):
            self.enum(row, f"enums[{at}]")
        for at, row in enumerate(self.rows(told.get("types", []), "types")):
            self.type(row, f"types[{at}]")
        tilesets = [
            self.tileset(row, f"tilesets[{at}]")
            for at, row in enumerate(self.rows(told.get("tilesets", []), "tilesets"))
        ]
        made = tuple(one for one in tilesets if one is not None)
        self.apart([(one.name.casefold(), one.place) for one in made], "has the name of")
        if "project" not in told:
            idle = next((key for key in ("enums", "types") if told.get(key)), None)
            if idle is not None:
                self.wrong(idle, 'go into a project, and the list names no "project"')
            elif not told.get("tilesets"):
                self.wrong("the list", 'has neither "tilesets" nor a "project": nothing to make')
        return TiledList(
            source, made, project, tuple(self.enums.values()), tuple(self.types.values())
        )

    def enum(self, told: object, place: str) -> None:
        given = self.object(told, place)
        if given is None:
            return
        name = self.type_name(given, place)
        place = _named(place, name)
        self.known(given, ("name", "values"), place)
        rows = self.rows(given.get("values"), f"{place}: values", some="text")
        values = [self.text(row, f"{place}: values[{at}]") for at, row in enumerate(rows)]
        said = [value for value in values if value is not None]
        twice = {value for value in said if said.count(value) > 1}
        for value in sorted(twice):
            self.wrong(f"{place}: values", f"has {value!r} twice")
        if name is not None:
            self.enums[name] = EnumType(name, tuple(said))

    def type(self, told: object, place: str) -> None:
        given = self.object(told, place)
        if given is None:
            return
        name = self.type_name(given, place)
        place = _named(place, name)
        self.known(given, ("name", "color", "fields", "places"), place)
        self.places(given, place)
        fields = self.values(given["fields"], f"{place}: fields") if "fields" in given else None
        made = ClassType(name or "", fields)
        if "color" in given:
            colour = self.colour(given["color"], f"{place}: color")
            made = made if colour is None else replace(made, color=colour)
        if name is not None:
            self.types[name] = made

    def type_name(self, given: Mapping[str, object], place: str) -> str | None:
        """The name of an enum or a type, which Tiled keeps in one row, beside its own."""
        name = self.text_of(given, "name", place)
        if name in VALUE_TYPES:
            self.wrong(f"{place}: name", f"{name!r} is a type of Tiled's own")
        elif name in self.enums or name in self.types:
            self.wrong(f"{place}: name", f"{name!r} is an enum or a type already")
        else:
            return name
        return None

    def tileset(self, told: object, place: str) -> Tileset | None:
        given = self.object(told, place)
        if given is None:
            return None
        name = self.file_name(given.get("name"), f"{place}: name")
        place = _named(place, name)
        self.known(given, ("name", "align", "tile", "tiles", "pictures"), place)
        align = None
        if "align" in given:
            align = self.one_of(given["align"], ALIGNMENTS, f"{place}: align")
        made = Tileset(name or "", align, place)
        if ("tiles" in given) == ("pictures" in given):
            self.wrong(place, 'must have either "tiles" or "pictures"')
            return None
        if "tiles" in given:
            tile = self.numbers(given.get("tile"), 2, f"{place}: tile", least=1)
            size = None if tile is None else (tile[0], tile[1])
            grounds = self.grounds(given["tiles"], size, place)
            made = replace(made, tile=size, grounds=grounds)
        else:
            if "tile" in given:
                self.wrong(f"{place}: tile", 'goes with "tiles"; a picture has its own size')
            made = self.with_things(made, given["pictures"])
        return made if name else None

    def grounds(self, told: object, tile: tuple[int, int] | None, place: str) -> tuple[Ground, ...]:
        rows = self.rows(told, f"{place}: tiles", some="tile")
        made = [self.ground(row, tile, f"{place}: tiles[{at}]") for at, row in enumerate(rows)]
        grounds = tuple(one for one in made if one is not None)
        self.apart([(one.name, one.place) for one in grounds], "has the name of")
        return grounds

    def ground(self, told: object, tile: tuple[int, int] | None, place: str) -> Ground | None:
        given = self.object(told, place)
        if given is None:
            return None
        name = self.text_of(given, "name", place)
        place = _named(place, name)
        self.known(given, ("name", "picture", "at", "collision", "places"), place)
        self.places(given, place)
        picture = self.picture(given.get("picture"), f"{place}: picture")
        at = self.numbers(given.get("at"), 2, f"{place}: at")
        collision = None
        if "collision" in given:
            collision = self.one_of(given["collision"], COLLISIONS, f"{place}: collision")
        if picture is not None and at is not None and tile is not None:
            self.inside((at[0], at[1], *tile), picture, f"{place}: at")
        if name is None or picture is None or at is None:
            return None
        return Ground(name, picture, (at[0], at[1]), cast("Collision | None", collision), place)

    def with_things(self, tileset: Tileset, told: object) -> Tileset:
        """``tileset`` with its pictures. One that is named wins over a folder that holds it."""
        place = f"{tileset.place}: pictures"
        rows = self.rows(told, place, some="picture or folder")
        groups: list[tuple[Path | None, list[Thing]]] = []
        for at, row in enumerate(rows):
            given = self.object(row, f"{place}[{at}]")
            if given is not None:
                groups.append(self.things(given, f"{place}[{at}]"))
        named = {
            file_key(one.picture)
            for folder, made in groups
            if folder is None
            for one in made
            if one.whole
        }
        things = [
            one
            for folder, made in groups
            for one in made
            if folder is None or file_key(one.picture) not in named
        ]
        self.apart(
            [
                ((file_key(one.picture), None if one.whole else one.rect), one.place)
                for one in things
            ],
            "names the same picture as",
        )
        folders = tuple(folder for folder, _ in groups if folder is not None)
        return replace(tileset, things=tuple(things), folders=folders)

    def things(self, given: dict[str, object], place: str) -> tuple[Path | None, list[Thing]]:
        """The pictures of one row: the folder they are from, or None and the one it names."""
        kind = self.text(given["class"], f"{place}: class") if "class" in given else None
        fields = self.types[kind].fields if kind in self.types else None
        properties = self.values(given.get("properties", {}), f"{place}: properties", fields, kind)
        if ("picture" in given) == ("folder" in given):
            self.wrong(place, 'must have either "picture" or "folder"')
            return None, []
        self.places(given, place)
        if "folder" in given:
            self.known(given, ("folder", "class", "properties", "places"), place)
            folder = self.path(given["folder"], f"{place}: folder")
            pictures = [] if folder is None else self.pictures_in(folder, f"{place}: folder")
            sized = [(one, self.size(one, f"{place}: folder: {one.name}")) for one in pictures]
            made = [
                Thing(one, size, None, kind, properties, f"{place} ({one.name})")
                for one, size in sized
                if size is not None
            ]
            return folder, made
        self.known(given, ("picture", "rect", "class", "properties", "places"), place)
        picture = self.picture(given["picture"], f"{place}: picture", PICTURES)
        rect = self.rect(given["rect"], picture, f"{place}: rect") if "rect" in given else None
        size = None if picture is None else self.size(picture, place)
        if picture is None or size is None or (rect is None and "rect" in given):
            return None, []
        return None, [Thing(picture, size, rect, kind, properties, place)]

    def places(self, given: Mapping[str, object], place: str) -> None:
        """Where a thing belongs, for whoever offers the list's things to choose from. It is read
        for its form alone: Tiled has nothing to keep it in, so nothing of it is written."""
        if "places" in given:
            rows = self.rows(given["places"], f"{place}: places", some="text")
            for at, row in enumerate(rows):
                self.text(row, f"{place}: places[{at}]")

    def rect(self, told: object, picture: Path | None, place: str) -> Rect | None:
        sides = self.numbers(told, 4, place)
        if sides is None:
            return None
        x, y, width, height = sides
        if not width or not height:
            self.wrong(place, "must be [x, y, width, height], and it has no width or no height")
            return None
        if picture is not None:
            self.inside((x, y, width, height), picture, place)
        return x, y, width, height

    # ---- values ----------------------------------------------------------------------------

    def values(
        self,
        told: object,
        place: str,
        fields: Mapping[str, Value] | None = None,
        kind: str | None = None,
    ) -> dict[str, Value]:
        """Values by their names. One named like one of ``fields``, those of the type ``kind``, is
        written as that field is, so that Tiled takes the one for the other."""
        given = self.object(told, place) or {}
        made: dict[str, Value] = {}
        for name, said in given.items():
            if self.text(name, f"{place}: a name in it") is None:
                continue
            value = self.value(said, f"{place}: {name}", (fields or {}).get(name), kind)
            if value is not None:
                made[name] = value
        return made

    def value(
        self, told: object, place: str, like: Value | None = None, kind: str | None = None
    ) -> Value | None:
        wanted = None if like is None else like.enum or like.type
        whose = "" if wanted is None else f", as the type {kind!r} has it"
        if isinstance(told, dict):
            given = cast("dict[str, object]", told)
            self.known(given, ("type", "value"), place)
            named = self.one_of(given.get("type"), (*VALUE_TYPES, *self.enums), f"{place}: type")
            if named is None:
                return None
            if "value" not in given:
                self.wrong(place, 'has no "value"')
                return None
            if wanted not in (None, named):
                self.wrong(f"{place}: type", f"must be {wanted}{whose}, not {named}")
                return None
            return self.typed(named, given["value"], f"{place}: value", whose)
        if wanted is None:
            wanted = _type_of(told)
        if wanted is None:
            self.wrong(
                place,
                f"must be true or false, a number, text or an object that says its type, not {_said(told)}",
            )
            return None
        return self.typed(wanted, told, place, whose)

    def typed(self, name: str, told: object, place: str, whose: str) -> Value | None:
        """``told`` as a value of the type or the enum ``name``."""
        if name in self.enums:
            allowed = self.enums[name].values
            if isinstance(told, str) and told in allowed:
                return Value("string", told, name)
            self.wrong(place, f"must be one of {', '.join(allowed)}{whose}, not {_said(told)}")
            return None
        fits, words = _FITS[name]
        if not fits(told):
            self.wrong(place, f"must be {words}{whose}, not {_said(told)}")
            return None
        value = cast("str | bool | int | float", told)
        if name == "file" and value:
            path = self.file(value, place)
            return None if path is None else Value(name, str(path))
        return Value(name, float(value) if name == "float" else value)

    def colour(self, told: object, place: str) -> str | None:
        value = self.typed("color", told, place, "")
        return None if value is None or not value.value else str(value.value)

    # ---- pictures and names ----------------------------------------------------------------

    def path(self, told: object, place: str) -> Path | None:
        said = self.text(told, place)
        if said is None:
            return None
        if self.this_computer and on_another_computer(said):
            self.wrong(place, f"{said} is on another computer; name one on this one")
            return None
        return Path(os.path.abspath(self.folder / said))

    def file(self, told: object, place: str, what: str = "file") -> Path | None:
        path = self.path(told, place)
        if path is not None and not path.is_file():
            self.wrong(place, f"no such {what}: {told}")
            return None
        return path

    def picture(self, told: object, place: str, kinds: Collection[str] = SUFFIXES) -> Path | None:
        """A picture of one of ``kinds``: any for one that is cut, Tiled's own for a tile."""
        path = self.file(told, place, "picture")
        if path is None or not self.of_kind(path, kinds, place):
            return None
        return path if self.size(path, place) is not None else None

    def of_kind(self, picture: Path, kinds: Collection[str], place: str) -> bool:
        if picture.suffix.lower() in kinds:
            return True
        what = "no picture Tiled is sure to read" if kinds is PICTURES else "no picture"
        self.wrong(place, f"{picture.name} is {what} (these are: {', '.join(sorted(kinds))})")
        return False

    def pictures_in(self, folder: Path, place: str) -> list[Path]:
        if not folder.is_dir():
            self.wrong(place, f"no such folder: {folder}")
            return []
        found = find_images(folder)
        if not found:
            self.wrong(place, f"there is no picture in {folder}")
        return [one for one in found if self.of_kind(one, PICTURES, place)]

    def size(self, picture: Path, place: str) -> tuple[int, int] | None:
        """How large ``picture`` is; its problem is said once, however often the list names it."""
        if picture not in self.sizes:
            self.sizes[picture] = None
            try:
                with Image.open(picture) as opened:
                    self.sizes[picture] = opened.size
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as wrong:
                self.wrong(place, f"{picture.name} cannot be read as a picture: {wrong}")
        return self.sizes[picture]

    def inside(self, box: Rect, picture: Path, place: str) -> None:
        size = self.size(picture, place)
        x, y, width, height = box
        if size is not None and (x + width > size[0] or y + height > size[1]):
            self.wrong(
                place,
                f"{width}x{height} at {x}, {y} is not inside {picture.name}, "
                f"which is {size[0]}x{size[1]}",
            )

    def file_name(self, told: object, place: str) -> str | None:
        """A name that is a file's too, on every system."""
        name = self.text(told, place)
        if name is None:
            return None
        device = name.split(".")[0].rstrip(" ").upper() in _DEVICES
        long = len(name.encode("utf-8")) > _MOST_BYTES
        if _NOT_IN_A_NAME.search(name) or name != name.strip(" .") or device or long:
            self.wrong(place, f"{name!r} is no name for a file on every system")
            return None
        return name

    # ---- shapes ----------------------------------------------------------------------------

    def wrong(self, place: str, what: str) -> None:
        self.problems.append(f"{place} {what}" if _reads_on(what) else f"{place}: {what}")

    def object(self, told: object, place: str) -> dict[str, object] | None:
        if isinstance(told, dict):
            return cast("dict[str, object]", told)
        self.wrong(place, f"must be an object, {{ }}, not {_said(told)}")
        return None

    def rows(self, told: object, place: str, *, some: str = "") -> list[object]:
        """``told`` as a list, of at least one of what ``some`` names."""
        if isinstance(told, list) and (told or not some):
            return cast("list[object]", told)
        wanted = f"a list of at least one {some}" if some else "a list, [ ]"
        self.wrong(place, f"must be {wanted}, not {_said(told)}")
        return []

    def known(self, given: Iterable[str], known: Sequence[str], place: str) -> None:
        unknown = [name for name in given if name not in known]
        if unknown:
            self.wrong(place, f"has no {', '.join(unknown)}; it takes {', '.join(known)}")

    def text(self, told: object, place: str) -> str | None:
        if told is None:
            self.wrong(place, "is missing")
        elif not isinstance(told, str) or not told.strip():
            self.wrong(place, f"must be text, not {_said(told)}")
        elif not _is_text(told):
            self.wrong(place, "holds half a character, which no file can")
        else:
            return told
        return None

    def text_of(self, given: Mapping[str, object], key: str, place: str) -> str | None:
        return self.text(given.get(key), f"{place}: {key}")

    def one_of(self, told: object, allowed: Sequence[str], place: str) -> str | None:
        if isinstance(told, str) and told in allowed:
            return told
        self.wrong(place, f"must be one of {', '.join(allowed)}, not {_said(told)}")
        return None

    def numbers(self, told: object, count: int, place: str, *, least: int = 0) -> list[int] | None:
        """``count`` whole numbers of at least ``least``."""
        row = cast("list[object]", told) if isinstance(told, list) else []
        whole = [
            one
            for one in row
            if isinstance(one, int) and not isinstance(one, bool) and least <= one <= _MOST_INT
        ]
        if len(row) == count == len(whole):
            return whole
        self.wrong(place, f"must be {count} whole numbers of at least {least}, not {_said(told)}")
        return None

    def apart(self, keyed: Iterable[tuple[object, str]], says: str) -> None:
        """Refuses two of one key."""
        seen: dict[object, str] = {}
        for key, place in keyed:
            if key in seen:
                self.wrong(place, f"{says} {seen[key]}")
            seen.setdefault(key, place)


def _named(place: str, name: str | None) -> str:
    """A place in the list with the name of what stands there, for whoever counts from one."""
    return place if name is None else f"{place} {name!r}"


def _reads_on(what: str) -> bool:
    return what.startswith(("must ", "has ", "is ", "go ", "goes ", "holds ", "names "))


def _said(told: object) -> str:
    """``told`` as the list writes it, cut short."""
    said = "nothing" if told is None else json.dumps(told, ensure_ascii=False)
    return said if len(said) <= 60 else f"{said[:57]}..."


def _is_text(told: str) -> bool:
    try:
        told.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def file_key(path: Path) -> str:
    """A file by where it lies, as this system tells files apart."""
    return os.path.normcase(os.path.abspath(path))


def _type_of(told: object) -> str | None:
    if isinstance(told, bool):
        return "bool"
    if isinstance(told, int):
        return "int"
    if isinstance(told, float):
        return "float"
    return "string" if isinstance(told, str) else None


def _is_number(told: object) -> bool:
    return isinstance(told, int | float) and not isinstance(told, bool)


def _is_int(told: object) -> bool:
    return isinstance(told, int) and not isinstance(told, bool) and abs(told) <= _MOST_INT


def _is_colour(told: object) -> bool:
    return isinstance(told, str) and (told == "" or _COLOUR.fullmatch(told) is not None)


# What a value of each of Tiled's types is, and how it is said.
_FITS: dict[str, tuple[Callable[[object], bool], str]] = {
    "bool": (lambda told: isinstance(told, bool), "true or false"),
    "int": (_is_int, f"a whole number of up to {_MOST_INT}"),
    # NaN and the infinities compare to nothing, and no JSON file holds them.
    "float": (
        lambda told: _is_number(told) and abs(cast("float", told)) <= sys.float_info.max,
        "a number",
    ),
    "string": (lambda told: isinstance(told, str) and _is_text(told), "text"),
    "color": (_is_colour, "a colour, #rrggbb (or Tiled's #aarrggbb)"),
    "file": (lambda told: isinstance(told, str) and _is_text(told), "the path of a file"),
    "object": (lambda told: _is_int(told) and cast("int", told) >= 0, "the id of an object, or 0"),
}
