"""The board: a game's ideas before anything is made (idea board canvas 2026-10-25).

A game has one or more boards (multiple boards canvas 2026-10-26, B + D-F), listed in
``boards.json`` (:class:`Boards`). A board is the items placed on it (pictures, markdown notes,
colour swatches, drawings, groups) and the relations drawn between them. Only the server writes a
board's file (``docsync``): the page, another window or a script sends changes to it as operations,
which are applied to the board as it is then, so no writer loses another's work; every page showing
it is told.

A picture is a library entry, pointed at and never copied, or a file of the board's own under
``.asset-workbench/board/`` (a dropped or pasted file, a render, which the gallery may let go of).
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
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

from PIL import Image, UnidentifiedImageError

from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import JsonFile
from workbench_sync import Batch, DocStore, OpError, Shape, Written

from . import clock
from .docsync import STORE, tell
from .projectdir import project_file, state_dir
from .vectors import REF, Vectors, clean_strokes, numbers_in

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


def _num(value, default: float = 0.0, lo: float = -1e7, hi: float = 1e7) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return round(min(hi, max(lo, float(value))), 2)


def _text(value, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _source(value) -> dict | None:
    if not isinstance(value, dict) or not isinstance(value.get("ref"), str):
        return None
    if value.get("kind") == "library" and value["ref"]:
        return {"kind": "library", "ref": value["ref"][:64]}
    if value.get("kind") == "board" and FILE_NAME.match(value["ref"]):
        return {"kind": "board", "ref": value["ref"]}
    return None


def _file_name(value) -> str:
    """A picture's original file name: its last part only, without what no file name may hold."""
    if not isinstance(value, str):
        return ""
    name = re.split(r"[\\/]", value)[-1]
    name = re.sub(r'[\x00-\x1f<>:"|?*]', "", name).strip().strip(".")
    return name[:MAX_FILE_NAME]


def _made(value) -> list[dict]:
    """What a thing was made into: ``{kind, label, ref?, tab?}`` each, the newest last."""
    made = []
    for raw in value if isinstance(value, list) else []:
        if not isinstance(raw, dict) or raw.get("kind") not in MADE_KINDS:
            continue
        link = {"kind": raw["kind"], "label": _text(raw.get("label"), 80)}
        for key, limit in (("ref", 64), ("tab", 8)):
            if isinstance(raw.get(key), str) and raw[key]:
                link[key] = raw[key][:limit]
        made.append(link)
    return made[-MAX_MADE:]


# What each kind of item is, as one record: what it keeps of its own beside the fields every item
# has (``clean``), what it is called (``name_of``, as the page's kinds.tsx nameOf says it), its line
# for a model (``line``), its block in the markdown export (``markdown``) and whether it shows a
# picture file (``pictured``: the zip and the exports carry the file). Adding a kind is one
# ``@kind`` here and its entry in the page's ui/static/panels/board/kinds.tsx; nothing else asks
# what kind an item is.
Cleaner = Callable[[dict, dict], dict | None]
Namer = Callable[[dict], str]
Block = Callable[[dict, dict[str, str]], str | None]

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


def kind_of(item: dict) -> Kind | None:
    return _KINDS.get(item.get("kind", ""))


def name_of(item: dict | None) -> str:
    """What the page calls a thing in a list, a relation or a link (kinds.tsx nameOf)."""
    if item is None:
        return "?"
    found = kind_of(item)
    return found.name_of(item) if found else item.get("kind", "")


def model_line(item: dict) -> str:
    """One thing as a model reads it: its kind, id and what it holds."""
    found = kind_of(item)
    return found.line(item) if found else f"{item['kind']} {item['id']}"


def markdown_block(item: dict, paths: dict[str, str]) -> str | None:
    """A thing's block in the markdown export; ``paths`` are the exported pictures' places."""
    found = kind_of(item)
    return found.markdown(item, paths) if found else None


def is_pictured(item: dict) -> bool:
    """Whether a thing shows a picture file, which an export carries beside it."""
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


def _note_line(item: dict) -> str:
    text = item.get("text", "")
    if len(text) > SHOWN_TEXT:
        text = text[:SHOWN_TEXT] + f"\n… ({len(text) - SHOWN_TEXT} more characters)"
    return f"{'page' if item.get('page') else 'note'} {item['id']}:\n{_indented(text, '    ')}"


def _swatch_line(item: dict) -> str:
    names = item.get("names", [])
    colours = [
        f"{hex_} {names[i]}" if i < len(names) and names[i] else hex_
        for i, hex_ in enumerate(item.get("colours", []))
    ]
    return f"swatch {item['id']}: {', '.join(colours)}"


def _colour(item: dict, at: int) -> str:
    name = (item.get("names") or [])[at : at + 1]
    return f"`{item['colours'][at]}`" + (f" {name[0]}" if name and name[0] else "")


def _swatch_markdown(item: dict, paths: dict[str, str]) -> str | None:
    colours = item.get("colours") or []
    return (
        "Colours: " + ", ".join(_colour(item, i) for i in range(len(colours))) if colours else None
    )


def _picture_markdown(item: dict, paths: dict[str, str]) -> str | None:
    if item["id"] not in paths:
        return None
    return f"![{item.get('name') or 'picture'}]({quote(paths[item['id']])})"


def _no_block(item: dict, paths: dict[str, str]) -> str | None:
    return None


@kind(
    "picture",
    name_of=lambda item: item.get("name") or "picture",
    line=lambda item: f"picture {item['id']}: {quoted(item.get('name', ''))}",
    markdown=_picture_markdown,
    pictured=True,
)
def _picture(raw: dict, item: dict) -> dict | None:
    source = _source(raw.get("source"))
    if source is None:
        return None
    item["source"] = source
    item["name"] = _text(raw.get("name"), 120)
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
def _note(raw: dict, item: dict) -> dict:
    item["text"] = _text(raw.get("text"), MAX_TEXT)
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
def _swatch(raw: dict, item: dict) -> dict:
    # A colour's name (coat, lantern) stands at its place in `names`; it goes with its colour.
    names = raw.get("names") if isinstance(raw.get("names"), list) else []
    kept = [
        (c.lower(), names[i] if i < len(names) else "")
        for i, c in enumerate(raw.get("colours") or [])
        if isinstance(c, str) and HEX.match(c.lower())
    ][:MAX_COLOURS]
    item["colours"] = [c for c, _ in kept]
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
def _ink(raw: dict, item: dict) -> dict | None:
    # The box its strokes were drawn in, as an SVG viewBox: a resize scales them, never rewrites them.
    item["vw"] = _num(raw.get("vw"), item["w"], 1, 20000)
    item["vh"] = _num(raw.get("vh"), item["h"], 1, 20000)
    # Its strokes: a vector file's ref, or (not stored yet) the strokes themselves.
    if isinstance(raw.get("vector"), str) and REF.match(raw["vector"]):
        item["vector"] = raw["vector"]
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
def _group(raw: dict, item: dict) -> dict:
    item["name"] = _text(raw.get("name"), 120)
    return item


KINDS = tuple(_KINDS)


def _item(raw) -> dict | None:
    if (
        not isinstance(raw, dict)
        or raw.get("kind") not in _KINDS
        or not ITEM_ID.match(str(raw.get("id", "")))
    ):
        return None
    item = {
        "id": raw["id"],
        "kind": raw["kind"],
        "x": _num(raw.get("x")),
        "y": _num(raw.get("y")),
        "w": _num(raw.get("w"), 200, 8, 20000),
        "h": _num(raw.get("h"), 160, 8, 20000),
    }
    if (
        isinstance(raw.get("group"), str)
        and ITEM_ID.match(raw["group"])
        and raw["kind"] not in CONTAINERS
    ):
        item["group"] = raw["group"]
    item = _KINDS[raw["kind"]].clean(raw, item)
    if item is None:
        return None
    made = _made(raw.get("made"))
    if made:
        item["made"] = made
    return item


def clean(data) -> dict:
    """The board as it may be kept: unknown items, broken relations and stray fields left out."""
    data = data if isinstance(data, dict) else {}
    items, seen, ink = [], set(), 0
    for raw in data.get("items") or []:
        item = _item(raw)
        if item is not None and "strokes" in item:
            # Past the board's inline ink, a drawing is left out whole.
            ink += numbers_in(item["strokes"])
            if ink > MAX_INK_NUMBERS:
                continue
        if item is not None and item["id"] not in seen:
            seen.add(item["id"])
            items.append(item)
        if len(items) >= MAX_ITEMS:
            break
    groups = {i["id"] for i in items if i["kind"] in CONTAINERS}
    for item in items:
        if item.get("group") not in groups:
            item.pop("group", None)
    edges, pairs = [], set()
    for raw in data.get("edges") or []:
        if not isinstance(raw, dict) or not ITEM_ID.match(str(raw.get("id", ""))):
            continue
        a, b = raw.get("from"), raw.get("to")
        if a not in seen or b not in seen or a == b or (a, b) in pairs:
            continue
        pairs.add((a, b))
        edge = {"id": raw["id"], "from": a, "to": b, "label": _text(raw.get("label"), 80)}
        if raw.get("loose") is True:
            edge["loose"] = True
        note = _text(raw.get("note"), MAX_EDGE_NOTE)
        if note.strip():
            edge["note"] = note
        edges.append(edge)
        if len(edges) >= MAX_EDGES:
            break
    return {"items": items, "edges": edges}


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

    def __init__(self, key: str, file: JsonFile, vectors: Vectors, store: DocStore = STORE) -> None:
        self.key = key
        self.file = file
        self.vectors = vectors
        self.store = store
        self.shape = Shape(("items", "edges"), self._cleaned)

    def snapshot(self) -> tuple[dict, int]:
        """The board, each drawing by its ``vector`` ref, and its rev."""
        return self.store.read(self.key, self.file.path, self.shape)

    def read(self, inline: bool = False) -> dict:
        """The board, each drawing by its ``vector`` ref; ``inline`` puts its strokes back instead
        (for an export, which stands on its own)."""
        doc, _ = self.snapshot()
        if inline:
            for item in doc["items"]:
                if item["kind"] == "ink":
                    item["strokes"] = self.vectors.get(item.pop("vector"))["strokes"]
        return doc

    def write(self, data: dict) -> dict:
        """The board replaced whole (an import, a copy, an older page), as kept."""
        return self.replace(data).doc

    def replace(self, data: dict) -> Written:
        """The board replaced whole, with its rev."""
        return self.store.replace(self.key, self.file.path, self.shape, data)

    def change(self, batch: Batch) -> Written:
        """``batch``'s operations applied to the board as it is now, cleaned and kept."""
        return self.store.apply(self.key, self.file.path, self.shape, batch)

    def kept(self) -> dict:
        """The board as its file holds it, nothing stored or looked up."""
        return clean(self.file.read())

    def things(self) -> int:
        """How many things are on it; a group counts, a relation does not."""
        return len(self.kept()["items"])

    def _cleaned(self, doc: dict) -> dict:
        return self._stored(clean(doc))

    def _stored(self, doc: dict) -> dict:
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
                elif not self.vectors.has(item["vector"]):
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
        return Board(f"board/{board_id}", self._file(board_id), self.vectors)

    def _file(self, board_id: str) -> JsonFile:
        if board_id == MAIN:
            return project_file(self.folder, "board")
        return JsonFile(state_dir(self.folder) / BOARDS / f"{board_id}.json")

    def _save(self, state: dict) -> dict:
        self.index.write(state)
        # Another window shows the same list: its tabs follow, and a board it shows that was
        # removed here is left for the active one.
        tell("list", list="boards")
        return self.payload()

    # ---- the pictures the boards share ----------------------------------------

    def keep_picture(self, data: bytes) -> dict:
        """A picture's bytes kept as a board file: {source, w, h}. Refuses what is no picture."""
        try:
            with Image.open(BytesIO(data)) as img:
                w, h, fmt = img.width, img.height, (img.format or "PNG").lower()
        except (UnidentifiedImageError, OSError):
            raise Invalid("board.picture.not_image", "that is no picture") from None
        ext = {"jpeg": "jpg", "png": "png", "webp": "webp", "gif": "gif"}.get(fmt)
        self.pictures.mkdir(parents=True, exist_ok=True)
        name = f"{secrets.token_hex(6)}.{ext or 'png'}"
        if ext:
            (self.pictures / name).write_bytes(data)
        else:
            with Image.open(BytesIO(data)) as img:
                img.save(self.pictures / name, "PNG")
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
            if i.get("source", {}).get("kind") == "board"
        }
        return sorted(p for p in self.pictures.iterdir() if p.is_file() and p.name not in named)

    def unused_vectors(self) -> list[Path]:
        """Vector files no drawing names, on any board, removed or not: the disk place's to prune."""
        return self.vectors.unused({i["vector"] for i in self._every_item() if "vector" in i})

    def library_refs(self) -> set[str]:
        """The library entries the boards' pictures point at (removed boards' too)."""
        return {
            item["source"]["ref"]
            for item in self._every_item()
            if isinstance(item.get("source"), dict) and item["source"].get("kind") == "library"
        }

    def _every_item(self) -> list[dict]:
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
