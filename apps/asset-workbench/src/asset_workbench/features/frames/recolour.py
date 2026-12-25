"""Recolour: the looks a game keeps, the sets a look can be laid on, and making them.

The finding and the arithmetic are sprite-packer's, the set operation sprite-workbench's
(``sprite_workbench.colours``, the derive op ``recolour``). This is what the game adds:

* **looks** are kept with the game (``.asset-workbench/recolours.json``): a name, what
  happens to which colour group, and the group table those ids come from. Each remembers
  the set it was made on and that set's **roots** in the item history, so every set made
  from the same source is offered it.
* a set's **family** is read from the lineage store: the sets of this game that share an
  ancestor with it (the same clip, the same still a clip began on, a set and its mirror).
* **making** lays one look on several sets, each a derive of its own (a new linked set,
  never an edit in place), and can pack each new set's sheet as its source's was.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, NotRequired, TypedDict, cast

from pydantic import BaseModel, Field

from sprite_packer.recolour import GroupTable, Move
from sprite_workbench import anchors as anchor_marks
from sprite_workbench import colours
from sprite_workbench.web.errors import Invalid, Missing, Refusal
from workbench_fs import write_atomic

from ... import clock, lineage
from ...catalog.repository import CatalogRepository
from ...projectdir import project_file
from ...services import sheets
from ...services.catalog_database import CatalogDatabase
from ...services.set_admin import renamed_sets
from ...studio import Studio
from ..catalog.catalog_service import CatalogService
from ..catalog.variations_made import MadeVariation, VariationOf, make_variation
from .layers import StudioLayers

if TYPE_CHECKING:
    from sprite_workbench import Workbench

    from .build_flow import BuildFlow

# How far the item history is walked for a set's roots, and down from them again.
DEPTH = 12
MAX_LOOKS = 200
MAX_SETS = 64


class TableBody(BaseModel):
    """A set's or a picture's colour groups as the page changed them: names, locks, groups
    joined or split."""

    table: dict


class LookBody(BaseModel):
    """A look as the page sends one to keep (``/build/recolour/looks``, ``/recolour/picture/looks``)."""

    name: str = Field(max_length=200)
    # Per group id, what happens to it: hue, saturation, lightness, target, flat.
    groups: dict[str, dict]
    # The colour groups the ids come from.
    table: dict


class KeptLook(TypedDict):
    """A look as the game keeps it."""

    name: str
    groups: dict[str, Move]
    table: GroupTable
    # The set it was made on (``library:<id>`` for one made on a picture of the assets, whose
    # label is ``picture``), and its roots in the item history.
    set: str
    family: list[str]
    at: str
    picture: NotRequired[str]


class FamilySet(TypedDict):
    """A set a look can be laid on: its name, its frames, and whether it has a saved sheet."""

    name: str
    count: int
    sheet: bool


class MadeSet(TypedDict):
    """What laying a look on one set made."""

    source: str
    name: str
    frames: int
    sheet: NotRequired[str | None]
    animations: NotRequired[list[str]]
    note: NotRequired[str]


Heard = Callable[[int, int], None]


# ---- the family ------------------------------------------------------------------


def roots_of_item(
    studio: Studio, me: Mapping[str, object]
) -> tuple[list[str], list[dict[str, object]]]:
    """The lineage keys of what the item ``me`` (a ``lineage.ref``) goes back to in the game's
    history (itself when nothing is recorded), and those items as the history names them."""
    up = lineage.default(studio.folder).walk(me, "up", DEPTH)
    has_parent = {edge["child"] for edge in up["edges"]}
    tops = {key: node for key, node in up["nodes"].items() if key not in has_parent}
    if not tops:
        return [lineage.key_of(me)], [dict(me)]
    return sorted(tops), [tops[key] for key in sorted(tops)]


def roots_of(studio: Studio, name: str) -> tuple[list[str], list[dict[str, object]]]:
    """The roots of the set ``name`` (see :func:`roots_of_item`)."""
    return roots_of_item(studio, lineage.ref("frameset", studio.folder, studio.set_rows.key(name)))


def family(studio: Studio, name: str) -> list[str]:
    """The other sets of this game made from the same source as ``name``: every frame set
    down from any of its roots, that is still there. Newest sets as the game lists them."""
    _, tops = roots_of(studio, name)
    return sets_under(studio, tops, apart=name)


def sets_under(
    studio: Studio, tops: list[dict[str, object]], *, apart: str | None = None
) -> list[str]:
    """The frame sets of this game down from any of ``tops`` (items of the history) that are
    still there, ``apart`` left out. Newest sets as the game lists them."""
    here = lineage.game_of(studio.folder)
    history = lineage.default(studio.folder)
    found: set[str] = set()
    for top in tops:
        down = history.walk(cast("dict", top), "down", DEPTH)
        for node in down["nodes"].values():
            if node["kind"] == "frameset" and node.get("project") == here:
                found.add(str(node["id"]))
    # The history keys a set by its id (by its name from before ids).
    return [
        s["name"]
        for s in studio.sets()
        if (s["name"] in found or s.get("id") in found) and s["name"] != apart
    ]


def _sheet_atlas(studio: Studio, name: str) -> Path:
    """Where the set ``name``'s own sheet's atlas is (or goes): named after the set."""
    return sheets.atlas_file(Path(studio.output_root_of(name)), name)


def _saved_sheet(studio: Studio, name: str) -> str | None:
    """A sheet saved from the set ``name``: its own first, else the first one started under a
    name of its own from it (`services/sheets.py`). None without one."""
    root = Path(studio.output_root_of(name))
    found = sheets.of_set(root, name, studio.set_rows.id_of(name))
    return next((each for each in found if sheets.atlas_file(root, each).is_file()), None)


def has_sheet(studio: Studio, name: str) -> bool:
    """Whether a sheet was saved from the set ``name``."""
    return _saved_sheet(studio, name) is not None


def family_sets(studio: Studio, name: str) -> list[FamilySet]:
    """``name`` first, then its family, each with its frame count and whether a sheet was saved."""
    counts = {s["name"]: int(s.get("count") or 0) for s in studio.sets()}
    if name not in counts:
        raise Missing("frameset.missing", "no frame set {name}", name=name)
    return [
        {"name": each, "count": counts[each], "sheet": has_sheet(studio, each)}
        for each in [name, *family(studio, name)]
    ]


# ---- the game's looks ---------------------------------------------------------------


def _offered(look: KeptLook, name: str, roots: list[str]) -> bool:
    """Whether the set ``name`` is offered ``look``: made on it, or on a set sharing a root."""
    return look["set"] == name or bool(set(roots) & set(look["family"]))


class Looks:
    """The looks a game keeps, in ``recolours.json``."""

    def __init__(self, folder: str | Path) -> None:
        self._folder = Path(folder)
        self._file = project_file(folder, "recolours")

    def _all(self) -> list[KeptLook]:
        """Every kept look, its family's history keys in the form they have now (a key written
        before games had ids names the game's folder; it is written back so on the next write)."""
        held = self._file.read()
        listed = held.get("looks") if isinstance(held, dict) else None
        looks = cast("list[KeptLook]", listed) if isinstance(listed, list) else []
        for look in looks:
            look["family"] = [lineage.key_upgraded(key, self._folder) for key in look["family"]]
        return looks

    def of(self, name: str, roots: list[str]) -> list[KeptLook]:
        """The looks the set ``name`` is offered."""
        return [look for look in self._all() if _offered(look, name, roots)]

    def keep(
        self, raw: object, name: str, roots: list[str], *, picture: str | None = None
    ) -> KeptLook:
        """Keep a look made on the set ``name``; one of that name the set was offered is
        replaced. ``picture`` is the label of the assets picture it was made on instead (then
        ``name`` is that picture's ``library:<id>``)."""
        look = colours.look_of(raw)
        table = look.get("table")
        if table is None:
            raise Invalid(
                "recolour.look_invalid",
                "the look does not read: {reason}",
                reason="it carries no colour groups",
            )
        kept: KeptLook = {
            "name": look["name"],
            "groups": look["groups"],
            "table": table,
            "set": name,
            "family": roots,
            "at": clock.now(),
        }
        if picture is not None:
            kept["picture"] = picture
        with self._file.lock:
            rest = [
                old
                for old in self._all()
                if not (old["name"] == kept["name"] and _offered(old, name, roots))
            ]
            if len(rest) >= MAX_LOOKS:
                raise Invalid(
                    "recolour.too_many_looks", "a game keeps at most {max} looks", max=MAX_LOOKS
                )
            self._file.write({"v": 1, "looks": [*rest, kept]})
        return kept

    def rename_set(self, name: str, to: str, keys: dict[str, str]) -> int:
        """A set renamed: the looks made on it say ``to``, and a root of a look's family that
        was the set (its key in the history, ``keys``: old to new) is its new key. Answers how
        many looks changed."""
        with self._file.lock:
            held = self._all()
            changed = 0
            for look in held:
                family = [keys.get(key, key) for key in look["family"]]
                if look["set"] == name or family != look["family"]:
                    look["set"] = to if look["set"] == name else look["set"]
                    look["family"] = family
                    changed += 1
            if changed:
                self._file.write({"v": 1, "looks": held})
        return changed

    def remove(self, look_name: str, name: str, roots: list[str]) -> None:
        with self._file.lock:
            held = self._all()
            rest = [
                old for old in held if not (old["name"] == look_name and _offered(old, name, roots))
            ]
            if len(rest) == len(held):
                raise Missing("recolour.no_look", "no look called {name}", name=look_name)
            self._file.write({"v": 1, "looks": rest})


# ---- making the sets --------------------------------------------------------------


def _carry_anchors(studio: Studio, source: str, made: str) -> None:
    """The source's anchors beside the new set's frames: a recolour moves no pixel's place, so
    they hold as they are."""
    bench = cast("Workbench", studio.bench(source))
    for where in (bench.current_folder(), bench.edit.output, bench.edit.folder):
        file = Path(where) / anchor_marks.FILE
        if file.is_file():
            shutil.copyfile(file, Path(studio.frame_files(made)[0]).parent / anchor_marks.FILE)
            return


def _snap_knobs(snapped: object) -> dict[str, object]:
    """The pixel-snap knobs a sheet was saved with, read back from what its atlas says was done."""
    if not isinstance(snapped, dict):
        return {}
    held = cast("dict[str, object]", snapped)
    knobs: dict[str, object] = {
        "pixel_snap": True,
        "pixel_size": "auto" if held.get("detected") else held.get("size"),
        "keep_size": held.get("size") != 1 and held.get("from") == held.get("to"),
    }
    palette = held.get("palette")
    if held.get("colors") and isinstance(palette, list):
        knobs["colors"] = held["colors"]
    return knobs


def _joined_knobs(spans: object) -> dict[str, object]:
    """The knobs that put other sets on a sheet, read back from its atlas's ``sets``."""
    if not isinstance(spans, list) or not spans:
        return {}
    rows = [cast("dict[str, object]", span) for span in spans if isinstance(span, dict)]
    own = next((place for place, span in enumerate(rows) if span.get("own")), 0)
    others = [span for place, span in enumerate(rows) if place != own]
    knobs: dict[str, object] = {
        "sets": [
            {"picture": span["picture"], "animation": span.get("animation")}
            if span.get("picture")
            else {"set": span.get("set"), "animation": span.get("animation")}
            for span in others
        ],
        "own_animation": rows[own].get("animation"),
        "own_at": own,
    }
    order = {str(span.get("set")): span["order"] for span in rows if span.get("order")}
    if order:
        knobs["frame_order"] = order
    return knobs


def knobs_of(atlas: dict[str, object]) -> dict[str, object]:
    """The pack knobs a saved sheet was made with, read back from its atlas (which records what
    was done, not what was asked): the layout and its numbers, the trim, the background, the
    engine files, the pixel snap, the frame data and the other sets on it."""
    settings = cast("dict[str, object]", atlas.get("settings") or {})
    sheet = cast("dict[str, object]", atlas.get("sheet") or {})
    knobs: dict[str, object] = {
        "mode": settings.get("layout") or "grid",
        **{
            key: settings[key]
            for key in ("trim", "padding", "margin", "max_width", "pot", "square")
            if key in settings
        },
    }
    if knobs["mode"] == "grid" and sheet.get("columns"):
        knobs["columns"] = sheet["columns"]
    background = settings.get("background")
    if isinstance(background, list):
        knobs["background"] = ",".join(str(part) for part in cast("list[object]", background))
    exports = atlas.get("exports")
    if isinstance(exports, list):
        knobs["exports"] = [e["engine"] for e in exports if isinstance(e, dict) and e.get("engine")]
    frames = atlas.get("frames")
    if isinstance(frames, list) and any(isinstance(f, dict) and f.get("data") for f in frames):
        knobs["frame_data"] = True
    return {**knobs, **_snap_knobs(atlas.get("pixel_snap")), **_joined_knobs(atlas.get("sets"))}


def pack_as_source(
    studio: Studio, flow: BuildFlow, source: str, made: str, names: dict[str, str]
) -> tuple[str | None, list[str]]:
    """Pack ``made``'s sheet as ``source``'s sheet was packed (``knobs_of``), its named
    animations and all: the source's atlas is laid where the new sheet's will be, so the pack
    carries its animations over as a sheet packed again keeps its own. The sheet's file and
    the animations' names; (None, []) when the source has no sheet."""
    held = _saved_sheet(studio, source)
    atlas = sheets.atlas(Path(studio.output_root_of(source)), held) if held else {}
    if not atlas:
        return None, []
    knobs = knobs_of(atlas)
    seeded = cast("dict[str, object]", renamed_sets({**atlas, "exports": []}, names))
    target = _sheet_atlas(studio, made)
    target.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(target, json.dumps(seeded, indent=2))
    bench = cast("Workbench", studio.bench(made))
    packed = flow.pack(
        bench,
        cast("dict", renamed_sets(knobs, names)),
        overwrite=True,
        layers=StudioLayers(studio),
    )
    return str(packed["output"]), [str(name) for name in packed.get("animations") or []]


def _packed(studio: Studio, flow: BuildFlow, each: MadeSet, names: dict[str, str]) -> None:
    """``each`` with its sheet packed as its source's was; a pack that is refused leaves the
    set made and says why in its ``note``."""
    try:
        each["sheet"], each["animations"] = pack_as_source(
            studio, flow, each["source"], each["name"], names
        )
    except Refusal as refused:
        each["sheet"], each["animations"] = None, []
        each["note"] = refused.message
        _sheet_atlas(studio, each["name"]).unlink(missing_ok=True)


def derive_sets(
    studio: Studio,
    look: KeptLook,
    sets: list[str],
    *,
    frames: dict | None = None,
    revision: str | None = None,
    opens: bool = True,
    heard: Heard | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> list[MadeSet]:
    """Lay ``look`` on each of ``sets`` as a new linked set (the first is the open one, with
    the page's hand work ``frames`` and its ``revision``; the new set made from it opens).
    The look's own table sorts every set's pixels, so the same colours move everywhere, and a
    set with no pixel of a group keeps what it has. Stopped between sets, it answers those made.
    With ``opens`` False no set is opened (a look laid on a picture's sets from the assets)."""
    if not sets or len(sets) > MAX_SETS:
        raise Invalid("recolour.set_count", "choose between 1 and {max} sets", max=MAX_SETS)
    known = {s["name"] for s in studio.sets()}
    for name in sets:
        if name not in known:
            raise Missing("frameset.missing", "no frame set {name}", name=name)
    knobs = {"name": look["name"], "groups": look["groups"], "table": look["table"]}
    made: list[MadeSet] = []
    for place, source in enumerate(sets):
        if should_stop is not None and should_stop():
            break
        first = place == 0
        built = studio.derive(
            "recolour",
            recolour=knobs,
            frames=frames if first else None,
            revision=revision if first else None,
            source=source,
            opens=first and opens,
        )
        _carry_anchors(studio, source, built["name"])
        made.append({"source": source, "name": built["name"], "frames": len(built["frames"])})
        if heard is not None:
            heard(place + 1, len(sets))
    return made


def pack_sets(studio: Studio, flow: BuildFlow, made: list[MadeSet]) -> None:
    """Each new set whose source has a saved sheet, packed as that sheet was."""
    names = {each["source"]: each["name"] for each in made}
    for each in made:
        _packed(studio, flow, each, names)


def variation_for(
    db: CatalogDatabase,
    studio: Studio,
    character: VariationOf,
    look: str,
    made: list[MadeSet],
    portrait: str | None = None,
) -> MadeVariation:
    """The character's variation for ``look``, its slots pointing at the sets ``made`` (and
    ``portrait``, a library id, its picture when given), in a catalog transaction of its own:
    after the sets' and the library's, before any pack that writes the catalog too."""
    renamed = {each["source"]: each["name"] for each in made}
    picture = {"kind": "library", "ref": portrait} if portrait else None
    with db.writing() as session:
        service = CatalogService(CatalogRepository(session))
        return make_variation(
            service, character["id"], look, str(studio.folder), renamed, portrait=picture
        )
