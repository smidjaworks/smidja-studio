"""The board: a game's ideas before anything is made (idea board canvas 2026-10-25).

A game has one or more boards (multiple boards canvas 2026-10-26, B + D-F), listed in
``boards.json`` (:class:`Boards`). A board is the items placed on it (pictures, markdown notes,
colour swatches, drawings, groups) and the relations drawn between them. Only the server writes a
board's file (``docsync``): the page, another window or a script sends changes to it as operations,
which are applied to the board as it is then, so no writer loses another's work; every page showing
it is told.

A picture is a library entry, pointed at and never copied, or a file of the board's own under
``.asset-workbench/board/`` (a dropped or pasted file, a render, which the gallery may let go of).
A library entry that moves (an animation file, a sheet with its animations) says so in its
``source`` and is drawn playing; the board takes its word for it.
A sound is a library track, pointed at the same way; the board keeps its ref and its name, and
the page plays it.
A character is a catalog character's card: its id there and its name as last seen. The board
is base code and knows no catalog: it keeps the two and checks neither; the page draws the
character as the catalog has it now, and keeps the catalog's link back to the board.
A board file no item names any more is left on disk until the disk place prunes it, so an undo on
the page can bring the item back.

A drawing's strokes are a vector file of their own (``vectors.py``, ``.asset-workbench/vectors/``),
the drawing on the board only its ``vector`` ref, so a change to a board carries no strokes. Strokes sent inline (an older page, a board zip, a board.json from before) are
stored as a vector when the board is written, and when it is read. A drawing whose vector is gone
is left out.

What an item of each kind keeps of its own is its ``@kind`` cleaner below; the page knows the
same kinds in ui/static/panels/board/kinds.tsx.

An item belongs to a group by its ``group`` field; the page sets it when the item is dropped inside
the group's frame and moves a group's items with it.

What a thing was made into (*make…*, canvas board M) is kept on it as ``made``: a character in the
catalog, prompts written into a generate tab, a palette handed to a tab. Each is a link the page
follows; the board does not check that what it points at is still there.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import TypeGuard, cast
from urllib.parse import quote

from PIL import Image

from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import JsonFile, JsonObject
from workbench_fs import portable_name, portable_part, write_atomic_bytes
from workbench_sync import Batch, DocStore, OpError, Shape, Written

from . import clock
from .board_shapes import (
    BoardDoc,
    CharacterItem,
    Edge,
    GroupItem,
    InkItem,
    Item,
    Made,
    NoteItem,
    PictureItem,
    Placed,
    SoundItem,
    Source,
    SwatchItem,
)
from .docsync import STORE, scope_of, tell
from .projectdir import project_file, state_dir
from .services import picture_file
from .vectors import REF, Vectors, clean_strokes, number, numbers_in

PICTURES = "board"
# What a board file is called: its id and the extension of what was dropped.
FILE_NAME = re.compile(r"^[0-9a-f]{12}\.(png|jpe?g|webp|gif)$")
MAX_ITEMS = 2000
MAX_EDGES = 4000
MAX_TEXT = 20000
# A relation's note, in markdown: a few lines about why, not a page.
MAX_EDGE_NOTE = 4000
MAX_COLOURS = 16
MAX_FILE_NAME = 255
# The name of the sheet animation a picture shows.
MAX_ANIM_NAME = 64
# Strokes sent inline (before they are stored as vectors): past this many numbers on one board,
# a drawing is left out whole.
MAX_INK_NUMBERS = 400_000
VECTORS = "vectors"
HEX = re.compile(r"^#[0-9a-f]{6}$")
ITEM_ID = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
MADE_KINDS = ("character", "asset", "background", "prompts", "palette")
MAX_MADE = 12
MAIN = "1"
FIRST_NAME = "ideas"
BOARDS = "boards"
MAX_BOARDS = 24
MAX_REMOVED = 8
MAX_NAME = 60


def _text(value, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _fields(value: object) -> dict[str, object]:
    """``value`` when it is a JSON object, else an empty one: what a cleaner reads from."""
    return cast("dict[str, object]", value) if isinstance(value, dict) else {}


def _listed(value: object) -> list[object]:
    """``value`` when it is a JSON array, else an empty one."""
    return cast("list[object]", value) if isinstance(value, list) else []


def _source(value: object) -> Source | None:
    fields = _fields(value)
    ref = fields.get("ref")
    if not isinstance(ref, str):
        return None
    if fields.get("kind") == "library" and ref:
        return _moving({"kind": "library", "ref": ref[:64]}, fields)
    if fields.get("kind") == "board" and FILE_NAME.match(ref):
        return {"kind": "board", "ref": ref}
    return None


def _moving(source: Source, fields: dict[str, object]) -> Source:
    """A library picture's ``source`` with what makes it move, when it says so: ``media`` (an
    animation file, or a sheet) and, for a sheet, ``anim``, the one of its animations it shows.
    Anything else is left out, and the picture is a still one."""
    media, anim = fields.get("media"), fields.get("anim")
    if media == "animation":
        source["media"] = "animation"
    elif media == "sheet":
        source["media"] = "sheet"
        if isinstance(anim, str) and anim and len(anim) <= MAX_ANIM_NAME:
            source["anim"] = anim
    return source


def _file_name(value) -> str:
    """A picture's original file name: its last part only, without what no file name may hold."""
    if not isinstance(value, str):
        return ""
    name = re.split(r"[\\/]", value)[-1]
    name = portable_part(name, "").strip().strip(".")
    return portable_name(name[:MAX_FILE_NAME])


def _made(value: object) -> list[Made]:
    """What a thing was made into: ``{kind, label, ref?, tab?}`` each, the newest last."""
    made: list[Made] = []
    for each in _listed(value):
        raw = _fields(each)
        made_kind = raw.get("kind")
        if not isinstance(made_kind, str) or made_kind not in MADE_KINDS:
            continue
        link: Made = {"kind": made_kind, "label": _text(raw.get("label"), 80)}
        ref, tab = raw.get("ref"), raw.get("tab")
        if isinstance(ref, str) and ref:
            link["ref"] = ref[:64]
        if isinstance(tab, str) and tab:
            link["tab"] = tab[:8]
        made.append(link)
    return made[-MAX_MADE:]


# What each kind of item is, as one record: what it keeps of its own beside the fields every item
# has (``clean``), what it is called (``name_of``, as the page's kinds.tsx nameOf says it), its line
# for a model (``line``), its block in the markdown export (``markdown``) and whether it shows a
# picture file (``pictured``: the zip and the exports carry the file). Adding a kind is one
# ``@kind`` here and its entry in the page's ui/static/panels/board/kinds.tsx; only code about one
# kind alone (a drawing's strokes, a character's card, a swatch's colours) still tests ``kind``.
Raw = dict[str, object]
Cleaner = Callable[[Raw, Placed], Item | None]
Namer = Callable[[Item], str]
Block = Callable[[Item, dict[str, str]], str | None]

# A note longer than this is shown to a model cut, with how much is left out.
SHOWN_TEXT = 2000


@dataclass(frozen=True)
class Kind:
    name: str
    clean: Cleaner
    name_of: Namer
    line: Namer
    markdown: Block
    container: bool = False
    pictured: bool = False


_KINDS: dict[str, Kind] = {}
# Kinds that hold others (a group): an item's ``group`` names one, and one is never in another.
CONTAINERS: set[str] = set()


def kind(
    name: str,
    *,
    name_of: Namer,
    line: Namer,
    markdown: Block,
    container: bool = False,
    pictured: bool = False,
) -> Callable[[Cleaner], Cleaner]:
    """Register a kind: the decorated ``(raw, item) -> item`` (or None to drop it) is what it keeps;
    the rest are its parts (see :class:`Kind`)."""

    def register(clean_it: Cleaner) -> Cleaner:
        _KINDS[name] = Kind(name, clean_it, name_of, line, markdown, container, pictured)
        if container:
            CONTAINERS.add(name)
        return clean_it

    return register


def kind_of(item: Mapping[str, object]) -> Kind | None:
    named = item.get("kind")
    return _KINDS.get(named) if isinstance(named, str) else None


def name_of(item: Item | None) -> str:
    """What the page calls a thing in a list, a relation or a link (kinds.tsx nameOf)."""
    if item is None:
        return "?"
    found = kind_of(item)
    return found.name_of(item) if found else item.get("kind", "")


def model_line(item: Item) -> str:
    """One thing as a model reads it: its kind, id and what it holds."""
    found = kind_of(item)
    return found.line(item) if found else f"{item['kind']} {item['id']}"


def markdown_block(item: Item, paths: dict[str, str]) -> str | None:
    """A thing's block in the markdown export; ``paths`` are the exported pictures' places."""
    found = kind_of(item)
    return found.markdown(item, paths) if found else None


def is_pictured(item: Mapping[str, object]) -> TypeGuard[PictureItem]:
    """Whether a thing shows a picture file, which an export carries beside it (only a picture
    does, so a pictured thing is a :class:`PictureItem`)."""
    found = kind_of(item)
    return bool(found and found.pictured)


def quoted(name: str) -> str:
    return json.dumps(name, ensure_ascii=False) if name else "(no name)"


def note_title(text: str) -> str:
    """A note's first heading or first line, as the page's titleOf reads it."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    head = next((line for line in lines if line.startswith("#")), lines[0] if lines else "")
    return head.lstrip("#").strip().strip("*_`~").replace("[", "").replace("]", "")[:80]


def _indented(text: str, by: str) -> str:
    return "\n".join(by + line for line in text.split("\n"))


def _note_line(item: Item) -> str:
    text = item.get("text", "")
    if len(text) > SHOWN_TEXT:
        text = text[:SHOWN_TEXT] + f"\n… ({len(text) - SHOWN_TEXT} more characters)"
    return f"{'page' if item.get('page') else 'note'} {item['id']}:\n{_indented(text, '    ')}"


def _named_colours(item: Item) -> list[tuple[str, str]]:
    """A swatch's colours, each with its name ("" for none); nothing for another kind."""
    if item["kind"] != "swatch":
        return []
    names = item.get("names", [])
    return [(c, names[i] if i < len(names) else "") for i, c in enumerate(item["colours"])]


def _swatch_line(item: Item) -> str:
    colours = [f"{hex_} {name}" if name else hex_ for hex_, name in _named_colours(item)]
    return f"swatch {item['id']}: {', '.join(colours)}"


def _swatch_markdown(item: Item, paths: dict[str, str]) -> str | None:
    colours = [f"`{hex_}`" + (f" {name}" if name else "") for hex_, name in _named_colours(item)]
    return "Colours: " + ", ".join(colours) if colours else None


def _picture_markdown(item: Item, paths: dict[str, str]) -> str | None:
    if item["id"] not in paths:
        return None
    return f"![{item.get('name') or 'picture'}]({quote(paths[item['id']])})"


def _picture_line(item: Item) -> str:
    """A picture as a model reads it, with what it is when it moves: ``picture p3: "Ember idle"
    (animation)``, ``(sheet, animation idle)``."""
    line = f"picture {item['id']}: {quoted(item.get('name', ''))}"
    if item["kind"] != "picture":
        return line
    source = item["source"]
    media = source.get("media")
    if media == "sheet":
        anim = source.get("anim")
        return line + (f" (sheet, animation {anim})" if anim else " (sheet)")
    return line + " (animation)" if media else line


def _no_block(item: Item, paths: dict[str, str]) -> str | None:
    return None


@kind(
    "picture",
    name_of=lambda item: item.get("name") or "picture",
    line=_picture_line,
    markdown=_picture_markdown,
    pictured=True,
)
def _picture(raw: Raw, placed: Placed) -> PictureItem | None:
    source = _source(raw.get("source"))
    if source is None:
        return None
    item: PictureItem = {
        **placed,
        "kind": "picture",
        "source": source,
        "name": _text(raw.get("name"), 120),
    }
    # The file it came from (fox girl.PNG), kept apart from its name, which the board renames.
    file = _file_name(raw.get("file"))
    if file:
        item["file"] = file
    return item


@kind(
    "note",
    name_of=lambda item: (
        note_title(item.get("text", "")) or ("untitled page" if item.get("page") else "note")
    ),
    line=_note_line,
    markdown=lambda item, paths: item.get("text", "").strip() or None,
)
def _note(raw: Raw, placed: Placed) -> NoteItem:
    item: NoteItem = {**placed, "kind": "note", "text": _text(raw.get("text"), MAX_TEXT)}
    if raw.get("page") is True:
        item["page"] = True
    return item


@kind(
    "swatch",
    name_of=lambda item: (
        f"{len(item.get('colours') or [])} colour"
        + ("" if len(item.get("colours") or []) == 1 else "s")
    ),
    line=_swatch_line,
    markdown=_swatch_markdown,
)
def _swatch(raw: Raw, placed: Placed) -> SwatchItem:
    # A colour's name (coat, lantern) stands at its place in `names`; it goes with its colour.
    names = _listed(raw.get("names"))
    kept = [
        (c.lower(), names[i] if i < len(names) else "")
        for i, c in enumerate(_listed(raw.get("colours")))
        if isinstance(c, str) and HEX.match(c.lower())
    ][:MAX_COLOURS]
    item: SwatchItem = {**placed, "kind": "swatch", "colours": [c for c, _ in kept]}
    named = [_text(n, 40) for _, n in kept]
    if any(named):
        item["names"] = named
    return item


@kind(
    "ink",
    name_of=lambda item: "drawing",
    line=lambda item: f"drawing {item['id']}",
    markdown=lambda item, paths: (
        f"![drawing]({paths[item['id']]})" if item["id"] in paths else None
    ),
)
def _ink(raw: Raw, placed: Placed) -> InkItem | None:
    # The box its strokes were drawn in, as an SVG viewBox: a resize scales them, never rewrites them.
    item: InkItem = {
        **placed,
        "kind": "ink",
        "vw": number(raw.get("vw"), placed["w"], 1, 20000),
        "vh": number(raw.get("vh"), placed["h"], 1, 20000),
    }
    # Its strokes: a vector file's ref, or (not stored yet) the strokes themselves.
    vector = raw.get("vector")
    if isinstance(vector, str) and REF.match(vector):
        item["vector"] = vector
        return item
    strokes = clean_strokes(raw.get("strokes"))
    if not strokes:
        return None
    item["strokes"] = strokes
    return item


@kind(
    "group",
    name_of=lambda item: item.get("name") or "group",
    line=lambda item: f"group {item['id']} {quoted(item.get('name', ''))}",
    markdown=_no_block,
    container=True,
)
def _group(raw: Raw, placed: Placed) -> GroupItem:
    return {**placed, "kind": "group", "name": _text(raw.get("name"), 120)}


@kind(
    "sound",
    name_of=lambda item: item.get("name") or "sound",
    line=lambda item: f"sound {item['id']}: {quoted(item.get('name', ''))}",
    markdown=lambda item, paths: f"Sound: {item.get('name') or 'sound'}",
)
def _sound(raw: Raw, placed: Placed) -> SoundItem | None:
    # A library track only: a sound is never a file of the board's own.
    source = _fields(raw.get("source"))
    ref = source.get("ref")
    if source.get("kind") != "library" or not isinstance(ref, str) or not ref:
        return None
    return {
        **placed,
        "kind": "sound",
        "source": {"kind": "library", "ref": ref[:64]},
        "name": _text(raw.get("name"), 120),
    }


def _character_line(item: Item) -> str:
    """A card as a model reads it: ``character c3: "Ember" (catalog 12)``."""
    line = f"character {item['id']}: {quoted(item.get('name', ''))}"
    return f"{line} (catalog {item['ref']})" if item["kind"] == "character" else line


@kind(
    "character",
    name_of=lambda item: item.get("name") or "character",
    line=_character_line,
    markdown=lambda item, paths: f"Character: {item.get('name') or 'character'}",
)
def _character(raw: Raw, placed: Placed) -> CharacterItem | None:
    # The catalog is never asked: a card whose character is gone is kept, and the page says so.
    ref = raw.get("ref")
    if not isinstance(ref, str) or not ref:
        return None
    return {
        **placed,
        "kind": "character",
        "ref": ref[:64],
        "name": _text(raw.get("name"), 120),
    }


KINDS = tuple(_KINDS)


def _item(value: object) -> Item | None:
    raw = _fields(value)
    item_kind, item_id = raw.get("kind"), raw.get("id")
    if not isinstance(item_kind, str) or item_kind not in _KINDS:
        return None
    if not isinstance(item_id, str) or not ITEM_ID.match(item_id):
        return None
    placed: Placed = {
        "id": item_id,
        "x": number(raw.get("x")),
        "y": number(raw.get("y")),
        "w": number(raw.get("w"), 200, 8, 20000),
        "h": number(raw.get("h"), 160, 8, 20000),
    }
    group = raw.get("group")
    if isinstance(group, str) and ITEM_ID.match(group) and item_kind not in CONTAINERS:
        placed["group"] = group
    item = _KINDS[item_kind].clean(raw, placed)
    if item is None:
        return None
    made = _made(raw.get("made"))
    if made:
        item["made"] = made
    return item


def clean(data: object) -> BoardDoc:
    """The board as it may be kept: unknown items, broken relations and stray fields left out."""
    fields = _fields(data)
    items = _items(_listed(fields.get("items")))
    return {"items": items, "edges": _edges(_listed(fields.get("edges")), items)}


def _items(listed: list[object]) -> list[Item]:
    """The items that can be kept, each id once, at most :data:`MAX_ITEMS`; an item in a group
    the board does not hold is taken out of it."""
    items: list[Item] = []
    seen: set[str] = set()
    ink = 0
    for raw in listed:
        item = _item(raw)
        if item is None or item["id"] in seen:
            continue
        if item["kind"] == "ink" and "strokes" in item:
            # Past the board's inline ink, a drawing is left out whole.
            ink += numbers_in(item["strokes"])
            if ink > MAX_INK_NUMBERS:
                continue
        seen.add(item["id"])
        items.append(item)
        if len(items) >= MAX_ITEMS:
            break
    groups = {i["id"] for i in items if i["kind"] in CONTAINERS}
    for item in items:
        if item.get("group") not in groups:
            item.pop("group", None)
    return items


def _edges(listed: list[object], items: list[Item]) -> list[Edge]:
    """The relations between kept items, one per ordered pair, at most :data:`MAX_EDGES`."""
    seen = {item["id"] for item in items}
    edges: list[Edge] = []
    pairs: set[tuple[str, str]] = set()
    for each in listed:
        raw = _fields(each)
        edge_id, a, b = raw.get("id"), raw.get("from"), raw.get("to")
        if not isinstance(edge_id, str) or not ITEM_ID.match(edge_id):
            continue
        if not isinstance(a, str) or not isinstance(b, str):
            continue
        if a not in seen or b not in seen or a == b or (a, b) in pairs:
            continue
        pairs.add((a, b))
        edge: Edge = {"id": edge_id, "from": a, "to": b, "label": _text(raw.get("label"), 80)}
        if raw.get("loose") is True:
            edge["loose"] = True
        note = _text(raw.get("note"), MAX_EDGE_NOTE)
        if note.strip():
            edge["note"] = note
        edges.append(edge)
        if len(edges) >= MAX_EDGES:
            break
    return edges


def as_board(doc: dict) -> BoardDoc:
    """A document the store kept through the board's shape: cleaned, so a :class:`BoardDoc`."""
    return cast("BoardDoc", doc)


def synced(doc: dict) -> dict:
    """:func:`clean` as workbench_sync takes it: a document in, a document out."""
    return dict(clean(doc))


def sync_refusal(refused: OpError) -> Invalid:
    """workbench_sync's refusal of a batch in the app's shape, each code said here (errors.py's CODES)."""
    params = refused.params
    if refused.code == "sync.batch_too_large":
        return Invalid("sync.batch_too_large", "at most {max} changes at once", max=params["max"])
    if refused.code == "sync.bad_version":
        return Invalid(
            "sync.bad_version", "changes of version {v} are not understood", v=params["v"]
        )
    return Invalid(
        "sync.bad_op", "change {index} is not one: {why}", index=params["index"], why=params["why"]
    )


class Board:
    """One board: its file, written only through the store (``docsync``), changed by operations
    or replaced whole. Its pictures and its drawings' vectors are the game's, kept by
    :class:`Boards`."""

    def __init__(
        self,
        key: str,
        file: JsonFile[JsonObject],
        vectors: Vectors,
        scope: str,
        store: DocStore = STORE,
    ) -> None:
        self.key = key
        self.scope = scope  # the game's token, told on every event of this board (docsync)
        self.file = file
        self.vectors = vectors
        self.store = store
        self.shape = Shape(("items", "edges"), self._synced)

    def snapshot(self) -> tuple[BoardDoc, int]:
        """The board, each drawing by its ``vector`` ref, and its rev."""
        doc, rev = self.store.read(self.key, self.file.path, self.shape, scope=self.scope)
        return as_board(doc), rev

    def read(self, inline: bool = False) -> BoardDoc:
        """The board, each drawing by its ``vector`` ref; ``inline`` puts its strokes back instead
        (for an export, which stands on its own)."""
        doc, _ = self.snapshot()
        if inline:
            for item in doc["items"]:
                if item["kind"] == "ink":
                    item["strokes"] = self.vectors.get(item.pop("vector"))["strokes"]
        return doc

    def write(self, data: Mapping[str, object]) -> BoardDoc:
        """The board replaced whole (an import, a copy, an older page), as kept."""
        return as_board(self.replace(data).doc)

    def replace(self, data: Mapping[str, object]) -> Written:
        """The board replaced whole, with its rev."""
        return self.store.replace(
            self.key, self.file.path, self.shape, dict(data), scope=self.scope
        )

    def change(self, batch: Batch) -> Written:
        """``batch``'s operations applied to the board as it is now, cleaned and kept."""
        return self.store.apply(self.key, self.file.path, self.shape, batch, scope=self.scope)

    def kept(self) -> BoardDoc:
        """The board as its file holds it, nothing stored or looked up."""
        return clean(self.file.read())

    def things(self) -> int:
        """How many things are on it; a group counts, a relation does not."""
        return len(self.kept()["items"])

    def _synced(self, doc: dict) -> dict:
        """The board cleaned and stored, as workbench_sync (which knows no board) keeps it."""
        return dict(self._stored(clean(doc)))

    def _stored(self, doc: BoardDoc) -> BoardDoc:
        """Each drawing's strokes stored as a vector, by its ref; a drawing whose vector is gone,
        or that cannot be one, is left out with its relations."""
        items = []
        for item in doc["items"]:
            if item["kind"] == "ink":
                if "strokes" in item:
                    try:
                        item["vector"] = self.vectors.put(
                            {"vw": item["vw"], "vh": item["vh"], "strokes": item.pop("strokes")}
                        )
                    except ValueError:  # Invalid: past a vector's numbers
                        continue
                elif not self.vectors.has(item.get("vector", "")):
                    continue
            items.append(item)
        if len(items) < len(doc["items"]):
            ids = {it["id"] for it in items}
            doc["edges"] = [e for e in doc["edges"] if e["from"] in ids and e["to"] in ids]
        doc["items"] = items
        return doc


def _rows(value, *keys: str) -> list[dict]:
    kept, seen = [], set()
    for row in value if isinstance(value, list) else []:
        if (
            isinstance(row, dict)
            and isinstance(row.get("id"), str)
            and row["id"].isdigit()
            and row["id"] not in seen
        ):
            seen.add(row["id"])
            kept.append(
                {
                    "id": row["id"],
                    **{k: row[k][:MAX_NAME] for k in keys if isinstance(row.get(k), str)},
                }
            )
    return kept


def _clean_index(data) -> dict:
    data = data if isinstance(data, dict) else {}
    boards = _rows(data.get("boards"), "name") or [{"id": MAIN, "name": FIRST_NAME}]
    removed = [
        r
        for r in _rows(data.get("removed"), "name", "removed_at")
        if r["id"] not in {b["id"] for b in boards}
    ]
    active = (
        data.get("active")
        if any(b["id"] == data.get("active") for b in boards)
        else boards[0]["id"]
    )
    return {"active": active, "boards": boards, "removed": removed}


class Boards:
    """A game's boards, kept in ``boards.json``, and the pictures they share.

    The first board, ``1``, is ``board.json`` at the top of ``.asset-workbench/``, so a game from
    before there were several boards opens on it unchanged; every other board is
    ``boards/<id>.json``. A removed board keeps its file, so it can be brought back, until
    :data:`MAX_REMOVED` newer ones push it out. Relations, ``[[links]]`` and ``made`` stay inside
    one board; the pictures folder is shared, and a picture is unused when no board, removed
    or not, names it.
    """

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)
        self.index = project_file(self.folder, "boards")
        self.pictures = state_dir(self.folder) / PICTURES
        self.vectors = Vectors(state_dir(self.folder) / VECTORS)
        self._lock = threading.RLock()

    # ---- reading -------------------------------------------------------------

    def state(self) -> dict:
        return _clean_index(self.index.read())

    @property
    def active_id(self) -> str:
        return self.state()["active"]

    def board(self, board_id: str) -> Board:
        """A board, open or removed; KeyError for one the game never had."""
        state = self.state()
        if board_id not in [b["id"] for b in state["boards"] + state["removed"]]:
            raise Missing("board.missing", "no board {id}", id=board_id)
        return self._board(board_id)

    def active(self) -> Board:
        return self.board(self.active_id)

    def payload(self) -> dict:
        """{active, boards: [{id, name, things}], removed: [{id, name, things, removed_at}]}."""
        state = self.state()
        return {
            "active": state["active"],
            "boards": [{**b, "things": self._board(b["id"]).things()} for b in state["boards"]],
            "removed": [{**r, "things": self._board(r["id"]).things()} for r in state["removed"]],
        }

    # ---- changing ------------------------------------------------------------

    def activate(self, board_id: str) -> dict:
        with self._lock:
            state = self.state()
            if board_id not in [b["id"] for b in state["boards"]]:
                raise Missing("board.missing", "no board {id}", id=board_id)
            state["active"] = board_id
            return self._save(state)

    def create(self, name: str = "", copy_of: str | None = None, doc: dict | None = None) -> dict:
        """A new board, made the active one: empty, a copy of ``copy_of``'s things, or ``doc``
        (a board brought back from its zip)."""
        with self._lock:
            state = self.state()
            if len(state["boards"]) >= MAX_BOARDS:
                raise Invalid(
                    "board.limit_reached",
                    "a game holds at most {max} boards; remove one first",
                    max=MAX_BOARDS,
                )
            if doc is not None:
                source = doc
            else:
                source = (
                    self.board(copy_of).read()
                    if copy_of is not None
                    else {"items": [], "edges": []}
                )
            used = [int(r["id"]) for r in state["boards"] + state["removed"]]
            used += [
                int(p.stem)
                for p in (state_dir(self.folder) / BOARDS).glob("*.json")
                if p.stem.isdigit()
            ]
            # Ids are never handed out twice, so a removed board's file is never another's.
            new_id = str(max([*used, 1]) + 1)
            names = {b["name"] for b in state["boards"]}
            if copy_of is not None and not name.strip():
                name = (
                    next(
                        b["name"] for b in state["boards"] + state["removed"] if b["id"] == copy_of
                    )
                    + " copy"
                )
            name = _free_name(name.strip()[:MAX_NAME] or f"board {new_id}", names)
            self._board(new_id).write(source)
            state["boards"].append({"id": new_id, "name": name})
            state["active"] = new_id
            return self._save(state)

    def rename(self, board_id: str, name: str) -> dict:
        with self._lock:
            state = self.state()
            row = next((b for b in state["boards"] if b["id"] == board_id), None)
            if row is None:
                raise Missing("board.missing", "no board {id}", id=board_id)
            name = name.strip()[:MAX_NAME]
            if not name:
                raise Invalid("board.no_name", "a board needs a name")
            if any(b["name"] == name for b in state["boards"] if b["id"] != board_id):
                raise Invalid("board.name_taken", "there is a board {name} already", name=name)
            row["name"] = name
            return self._save(state)

    def remove(self, board_id: str) -> dict:
        """Take a board off the list; its file stays until MAX_REMOVED newer ones push it out."""
        with self._lock:
            state = self.state()
            ids = [b["id"] for b in state["boards"]]
            if board_id not in ids:
                raise Missing("board.missing", "no board {id}", id=board_id)
            if len(ids) == 1:
                raise Invalid("board.last", "the last board cannot be removed")
            at = ids.index(board_id)
            row = state["boards"].pop(at)
            state["removed"].insert(0, {**row, "removed_at": clock.now()})
            for gone in state["removed"][MAX_REMOVED:]:
                self._file(gone["id"]).path.unlink(missing_ok=True)
            del state["removed"][MAX_REMOVED:]
            if state["active"] == board_id:
                state["active"] = state["boards"][min(at, len(state["boards"]) - 1)]["id"]
            return self._save(state)

    def bring_back(self, board_id: str) -> dict:
        with self._lock:
            state = self.state()
            row = next((r for r in state["removed"] if r["id"] == board_id), None)
            if row is None:
                raise Missing("board.not_removed", "no removed board {id}", id=board_id)
            if len(state["boards"]) >= MAX_BOARDS:
                raise Invalid(
                    "board.limit_reached",
                    "a game holds at most {max} boards; remove one first",
                    max=MAX_BOARDS,
                )
            state["removed"].remove(row)
            names = {b["name"] for b in state["boards"]}
            state["boards"].append(
                {"id": board_id, "name": _free_name(row.get("name") or f"board {board_id}", names)}
            )
            state["active"] = board_id
            return self._save(state)

    def _board(self, board_id: str) -> Board:
        return Board(f"board/{board_id}", self._file(board_id), self.vectors, scope_of(self.folder))

    def _file(self, board_id: str) -> JsonFile:
        if board_id == MAIN:
            return project_file(self.folder, "board")
        return JsonFile(state_dir(self.folder) / BOARDS / f"{board_id}.json")

    def _save(self, state: dict) -> dict:
        self.index.write(state)
        # Another window shows the same list: its tabs follow, and a board it shows that was
        # removed here is left for the active one.
        tell("list", scope_of(self.folder), list="boards")
        return self.payload()

    # ---- the pictures the boards share ----------------------------------------

    def keep_picture(self, data: bytes) -> dict:
        """A picture's bytes kept as a board file: {source, w, h}. Refuses what is no picture."""
        try:
            with Image.open(BytesIO(data)) as img:
                w, h, fmt = img.width, img.height, (img.format or "PNG").lower()
                ext = {"jpeg": "jpg", "png": "png", "webp": "webp", "gif": "gif"}.get(fmt)
                if ext is None:  # another format is kept as a PNG
                    data = picture_file.png_bytes(img)
        except picture_file.UNREADABLE:
            raise Invalid("board.picture.not_image", "that is no picture") from None
        name = f"{secrets.token_hex(6)}.{ext or 'png'}"
        write_atomic_bytes(self.pictures / name, data)
        return {"source": {"kind": "board", "ref": name}, "w": w, "h": h}

    def picture_file(self, name: str) -> Path:
        """A board file by its name. KeyError when there is none."""
        path = self.pictures / name
        if not FILE_NAME.match(name) or not path.is_file():
            raise Missing("board.picture.missing", "no board picture {name}", name=name)
        return path

    def unused_pictures(self) -> list[Path]:
        """Board files no board names (a removed one counts, so it comes back whole), the disk place's to prune."""
        if not self.pictures.is_dir():
            return []
        named = {
            i["source"]["ref"]
            for i in self._every_item()
            if i["kind"] == "picture" and i["source"]["kind"] == "board"
        }
        return sorted(p for p in self.pictures.iterdir() if p.is_file() and p.name not in named)

    def unused_vectors(self) -> list[Path]:
        """Vector files no drawing names, on any board, removed or not: the disk place's to prune."""
        return self.vectors.unused(
            {i["vector"] for i in self._every_item() if i["kind"] == "ink" and "vector" in i}
        )

    def library_refs(self) -> set[str]:
        """The library entries the boards' pictures and sounds point at (removed boards' too)."""
        return {
            item["source"]["ref"]
            for item in self._every_item()
            if (item["kind"] == "picture" or item["kind"] == "sound")
            and item["source"]["kind"] == "library"
        }

    def character_cards(self, character_id: str) -> int:
        """How many cards of the catalog character ``character_id`` stand on the boards that are
        not removed: what is left saying *no longer in the catalog* once it goes."""
        return sum(
            1
            for row in self.state()["boards"]
            for item in self._board(row["id"]).kept()["items"]
            if item["kind"] == "character" and item["ref"] == character_id
        )

    def _every_item(self) -> list[Item]:
        state = self.state()
        return [
            item
            for row in state["boards"] + state["removed"]
            for item in self._board(row["id"]).kept()["items"]
        ]


def _free_name(name: str, taken: set[str]) -> str:
    """``name``, or ``name 2``, ``name 3`` … when another board has it."""
    if name not in taken:
        return name
    n = 2
    while f"{name} {n}" in taken:
        n += 1
    return f"{name} {n}"
