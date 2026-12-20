"""The board tools for pictures, sounds and drawings: list what the game has to put on a board,
put a picture on one (a file, a library entry, a render) or a sound (a library track), draw
strokes, look at a picture (on a board, kept in the library or rendered) and read its colours."""

from __future__ import annotations

import base64
import math
from io import BytesIO
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from palette_extractor import extract_palette
from PIL import Image, UnidentifiedImageError

from sprite_workbench.web.errors import Invalid
from workbench_agent import Image as ToolImage

from ....agent_tools import FILES, Answer, Caller
from ....board_shapes import InkItem, PictureItem, SoundItem, Stroke
from ....services import picture_file
from ....uploads import MB
from ....web.wire import MAX_UPLOAD_BYTES
from ..board_pictures import Listed
from .opened import new_id, opened
from .text import title
from .tools import add
from .workbench import boards_of

# A picture's long side as the page places one (model.ts fitted), and the smallest side.
PICTURE_SIDE = 240
MIN_SIDE = 16
# A picture that moves (an animation, a sheet) is at least this on its long side: pixel art is
# often a few dozen px, so it is grown by a whole number, as the page does (model.ts frameOf).
MOVING_SIDE = 96
# A drawing's long side when no size is asked: as drawn, up to this.
DRAWING_SIDE = 480
# What a picture is answered at for a model to see, when no size is asked.
VIEW_SIDE = 1024
# The most an image that cannot be shrunk here may weigh to be answered as it is.
MAX_RAW = 4 << 20
# How many colours read_palette reads when no count is asked, as the generate step does.
PALETTE_COLOURS = 5
# How many list_pictures lists when no limit is asked.
LISTED = 40
IMAGE_FILES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def fit(w: float, h: float, side: float, grow: bool) -> tuple[float, float]:
    """w×h scaled so its long side is ``side``; never enlarged unless ``grow``."""
    scale = side / max(w, h, 1)
    if not grow:
        scale = min(1, scale)
    return max(MIN_SIDE, _round(w * scale)), max(MIN_SIDE, _round(h * scale))


def _frame(chosen: dict, size: float | None) -> tuple[float, float]:
    """The frame a chosen picture is placed with: its long side ``size`` when asked, else as the
    page places one, a moving one grown by a whole number until it can be seen."""
    w, h = chosen["w"], chosen["h"]
    if size:
        return fit(w, h, size, True)
    if chosen["source"].get("media") and 0 < max(w, h) < MOVING_SIDE:
        times = math.ceil(MOVING_SIDE / max(w, h))
        return float(w * times), float(h * times)
    return fit(w, h, PICTURE_SIDE, False)


def _round(value: float) -> float:
    """Half away from zero, as Go's math.Round."""
    return float(math.floor(value + 0.5))


def _remote(path: str) -> bool:
    """Whether ``path`` names another computer or a device (a UNC path, as ``//host/share``,
    either slash): opening one would send this computer's sign-in to it, so a file must be on
    this one."""
    return path.replace("\\", "/").startswith("//")


def _read_file(path: str) -> tuple[str, bytes]:
    if _remote(path):
        raise Invalid(
            "agent.remote_file",
            "{path} is on another computer; add_picture reads a file on this one only",
            path=path,
        )
    file = Path(path)
    if file.suffix.lower() not in IMAGE_FILES:
        raise Invalid(
            "agent.file.not_image",
            "{path} is not a picture the board takes (PNG, JPEG, WebP, GIF or BMP)",
            path=path,
        )
    try:
        size = file.stat().st_size
        if size > MAX_UPLOAD_BYTES:
            raise Invalid(
                "agent.file.too_large",
                "{path} is {mb} MB; the board takes {max_mb} MB at most",
                path=path,
                mb=size // MB,
                max_mb=MAX_UPLOAD_BYTES // MB,
            )
        return file.name, file.read_bytes()
    except OSError as failed:
        raise Invalid(
            "agent.file.unreadable", "cannot read {path}: {why}", path=path, why=failed.strerror
        ) from None


def _line(row: Listed) -> str:
    """A listed row as a line a model reads: its ids first, as add_picture takes them."""
    ids = {"library_id": row.get("library_id"), "render_id": row.get("render_id")}
    said = [f"{key} {value}" for key, value in ids.items() if value]
    said += [row["kind"], f'"{row["name"]}"']
    said += ["kept"] * row["kept"] + ["starred"] * row["starred"]
    said += [" ".join(f"#{tag}" for tag in row["tags"])] * bool(row["tags"])
    prompt = row.get("prompt")
    return " · ".join(said) + (f": {prompt}" if prompt else "")


def list_pictures(args: dict, caller: Caller) -> Answer:
    rows = boards_of(caller).pictures(args.get("q") or "")
    if "kept" in args:
        rows = [row for row in rows if row["kept"] == args["kept"]]
    if args.get("kind"):
        rows = [row for row in rows if row["kind"] == args["kind"]]
    offset = args.get("offset") or 0
    shown = rows[offset : offset + (args.get("limit") or LISTED)]
    more = offset + len(shown) < len(rows)
    listed = {"pictures": shown, "total": len(rows), "offset": offset, "more": more}
    return Answer(listed, text=_listed_text(shown, offset, len(rows)))


def _listed_text(shown: list[Listed], offset: int, total: int) -> str:
    """The rows as lines, then which of how many they are and how to list the next."""
    if not shown:
        return f"nothing past the first {total}" if total else "nothing to list"
    text = "\n".join(_line(row) for row in shown)
    last = offset + len(shown)
    if len(shown) < total:
        text += f"\n({offset + 1}-{last} of {total}"
        text += f"; offset {last} lists the next)" if last < total else ")"
    return text


def _chosen(args: dict, caller: Caller) -> dict:
    """{source, w, h, name, file} for exactly one of a file, a library entry and a render."""
    given = [key for key in ("file", "library_id", "render_id") if args.get(key)]
    if len(given) != 1:
        raise Invalid(
            "agent.picture.choose_one", "give exactly one of file, library_id and render_id"
        )
    target = boards_of(caller)
    if args.get("library_id"):
        return target.picture_from_library(args["library_id"])
    if args.get("render_id"):
        return target.picture_from_render(args["render_id"])
    if not caller.allows(FILES):
        raise Invalid(
            "agent.no_files",
            "files on this computer are not offered here; use a library_id or a render_id",
        )
    return target.picture_from_file(*_read_file(args["file"]))


def add_picture(args: dict, caller: Caller) -> Answer:
    chosen = _chosen(args, caller)
    if chosen.get("kind") == "sound":
        raise Invalid(
            "agent.picture.is_sound",
            "library entry {id} is a sound, not a picture; put it on the board with add_sound",
            id=args["library_id"],
        )
    return placed(chosen, args, caller)


def placed(chosen: dict, args: dict, caller: Caller) -> Answer:
    """A chosen picture ({source, w, h, name, file}) put on the board ``args`` name, where
    they say (``group``, ``near``), sized and named as they say."""
    board = opened(boards_of(caller), args.get("board"))
    w, h = _frame(chosen, args.get("size"))
    item: PictureItem = {
        "id": new_id(board),
        "kind": "picture",
        "x": 0,
        "y": 0,
        "w": w,
        "h": h,
        "source": chosen["source"],
        "name": args.get("name") or chosen["name"],
    }
    if chosen.get("file"):
        item["file"] = chosen["file"]
    return add(boards_of(caller), board, item, args.get("group"), args.get("near"))


def add_sound(args: dict, caller: Caller) -> Answer:
    chosen = boards_of(caller).picture_from_library(args["library_id"])
    if chosen.get("kind") != "sound":
        raise Invalid(
            "agent.sound.not_track",
            "library entry {id} is no sound; put a picture on the board with add_picture",
            id=args["library_id"],
        )
    board = opened(boards_of(caller), args.get("board"))
    item: SoundItem = {
        "id": new_id(board),
        "kind": "sound",
        "x": 0,
        "y": 0,
        "w": chosen["w"],
        "h": chosen["h"],
        "source": chosen["source"],
        "name": args.get("name") or chosen["name"],
    }
    return add(boards_of(caller), board, item, args.get("group"), args.get("near"))


# How far a drawing's points may span, each way, in its own box: far past any board.
MAX_SPAN = 100_000


def drawn(strokes: list[dict]) -> tuple[list[Stroke], float, float]:
    """The strokes moved to their own corner (a margin of half the widest pen round them), their
    points to a tenth, and the box they are in."""
    xs, ys, widest = [], [], 1.0
    for index, stroke in enumerate(strokes, 1):
        points = stroke["points"]
        if len(points) < 2 or len(points) % 2:
            raise Invalid(
                "agent.stroke", "stroke {index}: points are x, y pairs, at least one", index=index
            )
        widest = max(widest, stroke["size"])
        xs += points[0::2]
        ys += points[1::2]
    left, top = min(xs), min(ys)
    if max(xs) - left > MAX_SPAN or max(ys) - top > MAX_SPAN:
        raise Invalid(
            "agent.drawing.too_wide",
            "a drawing's points span at most {span} each way",
            span=MAX_SPAN,
        )
    margin = math.ceil(widest / 2) + 2
    out: list[Stroke] = []
    for stroke in strokes:
        shifted = [
            _round((value - (top if i % 2 else left) + margin) * 10) / 10
            for i, value in enumerate(stroke["points"])
        ]
        # As the tool's schema has them; the board cleans them again when it keeps the drawing.
        out.append(cast("Stroke", {**stroke, "points": shifted}))
    return out, max(xs) - left + 2 * margin, max(ys) - top + 2 * margin


def add_drawing(args: dict, caller: Caller) -> Answer:
    strokes, vw, vh = drawn(args["strokes"])
    board = opened(boards_of(caller), args.get("board"))
    side, grow = (args["size"], True) if args.get("size") else (DRAWING_SIDE, False)
    w, h = fit(vw, vh, side, grow)
    item: InkItem = {
        "id": new_id(board),
        "kind": "ink",
        "x": 0,
        "y": 0,
        "w": w,
        "h": h,
        "vw": vw,
        "vh": vh,
        "strokes": strokes,
    }
    return add(boards_of(caller), board, item, args.get("group"), args.get("near"))


def fitted(data: bytes, longest: int) -> tuple[bytes, str, int, int]:
    """The picture with its long side at most ``longest``: (bytes, mime, width, height). A PNG or
    JPEG small enough is answered as it is; a WebP or AVIF this cannot read is answered as it is
    when small enough, since a model reads those too; anything else is refused."""
    try:
        img = Image.open(BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        if _sniffed(data) == UNKNOWN:
            raise _unreadable() from None
        if len(data) > MAX_RAW:
            raise Invalid(
                "agent.picture.unshrinkable",
                "this picture's format cannot be shrunk here and it is too large to send as it is",
            ) from None
        return data, _sniffed(data), 0, 0
    fmt = (img.format or "").lower()
    if max(img.size) <= longest and fmt in ("png", "jpeg"):
        return data, f"image/{fmt}", img.width, img.height
    img.thumbnail((longest, longest), Image.Resampling.LANCZOS)
    if fmt == "jpeg":
        out = BytesIO()
        img.convert("RGB").save(out, "JPEG", quality=85)
        return out.getvalue(), "image/jpeg", img.width, img.height
    if img.mode not in ("RGB", "RGBA", "L", "LA"):
        img = img.convert("RGBA")
    return picture_file.png_bytes(img), "image/png", img.width, img.height


UNKNOWN = "application/octet-stream"


def _sniffed(data: bytes) -> str:
    """An image's media type by its first bytes, for one Pillow cannot read."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return UNKNOWN


def _unreadable() -> Invalid:
    return Invalid("agent.picture.unreadable", "this picture's file cannot be read as an image")


class Looked(TypedDict):
    """Which picture a look names, as view_picture and read_palette answer it: a board's thing
    (``board``, ``id``), a library entry or a render, and its name."""

    board: NotRequired[str]
    id: NotRequired[str]
    library_id: NotRequired[str]
    render_id: NotRequired[str]
    name: str


def _picture(args: dict, caller: Caller) -> tuple[Looked, str, Path]:
    """Exactly one of a board's picture ``id``, a ``library_id`` and a ``render_id``: what it
    is, how a line names it, and the picture's file. Looking puts nothing on a board."""
    given = [key for key in ("id", "library_id", "render_id") if args.get(key)]
    if len(given) != 1:
        raise Invalid("agent.look.choose_one", "give exactly one of id, library_id and render_id")
    target = boards_of(caller)
    if args.get("library_id"):
        path, name = target.library_file(args["library_id"])
        return (
            {"library_id": args["library_id"], "name": name},
            f"library_id {args['library_id']}",
            path,
        )
    if args.get("render_id"):
        path, name = target.render_file(args["render_id"])
        return (
            {"render_id": args["render_id"], "name": name},
            f"render_id {args['render_id']}",
            path,
        )
    board = opened(target, args.get("board"))
    item = board.thing(args["id"])
    if item["kind"] != "picture":
        raise Invalid(
            "agent.not_picture", "{id} is a {kind}, not a picture", id=args["id"], kind=item["kind"]
        )
    looked: Looked = {"board": board.id, "id": item["id"], "name": title(item)}
    return looked, f"picture {item['id']}", target.picture_file(item["source"])


def view_picture(args: dict, caller: Caller) -> Answer:
    looked, said, path = _picture(args, caller)
    data, mime, width, height = fitted(path.read_bytes(), args.get("size") or VIEW_SIDE)
    seen = {**looked, "width": width, "height": height}
    image: ToolImage = {"data": base64.b64encode(data).decode("ascii"), "mime": mime}
    # What the picture is, beside it: for a model that reads it, and one that cannot see images.
    about = f'{said} "{looked["name"]}", {width}×{height}'
    return Answer(seen, text=about, image=image)


def read_palette(args: dict, caller: Caller) -> Answer:
    looked, said, path = _picture(args, caller)
    # As the generate step's "from an image" reads one: k-means, the most important first.
    try:
        image = Image.open(path)
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise _unreadable() from None
    with image:
        palette = _palette(image, args)
    colours = [{"hex": c.hex, "role": c.role, "share": c.share} for c in palette.colours]
    read = {**looked, "colours": colours}
    told = ", ".join(f"{c['hex']} {c['role']} {c['share']:.0%}" for c in colours)
    return Answer(read, text=f'colours of {said} "{looked["name"]}": {told}')


def _palette(image: Image.Image, args: dict):
    try:
        return extract_palette(
            [image],
            colors=args.get("colours") or PALETTE_COLOURS,
            method="kmeans",
            order="importance",
            accents=args.get("accents") or "keep",
        )
    except ValueError:  # every pixel clear
        raise Invalid(
            "palette.clear_picture", "the picture is clear all over; there is no colour to take"
        ) from None
