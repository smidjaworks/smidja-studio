"""The pack stage: sprite-packer's packer, with the sheet drawn as you turn it.

Sources are loaded once per trim setting and cached, so turning a layout knob
after that is pure geometry. A preview composites the real sheet and
downscales it for the wire; a save runs sprite-packer's own writer, so the
sheet, atlas and manifest land exactly as ``pack-sprites`` would have written
them.

A sheet packed again keeps the named animations its atlas carried (they are
made on the animate stage), less any frame the new sheet no longer has.

Other frame sets may join the open set's sheet (``sets``: a character's idle, run and attack on
one atlas). Their frames follow one another in the order given, the open set's at ``own_at``
among them (first unless moved); each brings an animation named in its row, and the atlas keeps
them under ``sets`` (the open set's marked ``own``) so the page, a later pack and compose know
where each set's frames sit.

A single **picture** may join the sheet as a set does (``{"picture": name}`` among ``sets``): one
cell and a one-frame animation named after it. It is copied beside the set's other outputs
(``PackStage.pictures``, ``<output root>/pack/<set>-pictures/<name>.png``), as compose keeps the
pictures it is given, since a render's id, a library entry or a dropped file may all be gone by
the next save.

Each set's frame pictures may sit on the sheet in another order than their files' (knob
``frame_order``: a set's file names in the order wanted). The files keep their names; the atlas
keeps the order (``sets[].order``), and a save moves every kept animation's frames with their
pictures, so each still plays what it played.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from PIL import Image

from animation_builder import parse_durations
from sprite_packer import (
    ENGINES,
    Source,
    build_atlas,
    compose,
    export_path,
    find_images,
    load,
    parsing,
    set_animations,
    snap_sources,
    whole_sheet,
)
from sprite_packer import pack as pack_sources
from sprite_packer import write_sheet as write_packed
from sprite_packer.engines import DEFAULT_FPS
from sprite_packer.layout import DEFAULT_MAX_WIDTH
from sprite_packer.mirror import packed_count
from sprite_packer.parsing import ParseError
from workbench_fs import write_atomic_bytes

from . import anchors as anchor_marks
from .atomic import write_json
from .knobs import maybe_whole, whole
from .refusals import Exists, Invalid, Missing, invalid_on
from .size import DEFAULT_FLAG, Measure, measure, median_height

if TYPE_CHECKING:
    from .compose import Layers

# The preview is a picture to look at, not pixels to ship, so it never needs
# to be wider than a screen comfortably shows.
PREVIEW_MAX_WIDTH = 1280

# Snapped source sets kept at once. Every pixel size or colour count typed makes a new
# one; the layout and the before/after preview want the latest two, nothing older.
SNAPPED_KEPT = 2

MODES = ("grid", "packed")

# Sets that may join one sheet besides the open one.
MAX_JOINED = 32

# A picture on the sheet is named among the sets as ``picture:<name>``; no folder is called so.
PICTURE = "picture:"
MAX_PICTURE_BYTES = 32 * 1024 * 1024
MAX_PICTURE_SIDE = 4096
_PICTURE_NAME = re.compile(r"[^A-Za-z0-9 _.-]+")

# What a picture handed in is refused as, by who keeps it: pack's sheet pictures, compose's
# imported layers. The codes are the area's (spelled out, so the code registry can check them);
# the checks are the same.
_REFUSALS: dict[str, dict[str, Callable[[], Invalid]]] = {
    "pack": {
        "large": lambda: Invalid("pack.picture_too_large", "that picture is too large"),
        "unusable": lambda: Invalid(
            "pack.picture_unusable", "that is not a picture the sheet can use"
        ),
        "wide": lambda: Invalid(
            "pack.picture_too_wide",
            "a picture on the sheet is at most {max} px on a side",
            max=MAX_PICTURE_SIDE,
        ),
    },
    "compose": {
        "large": lambda: Invalid("compose.picture_too_large", "that picture is too large"),
        "unusable": lambda: Invalid(
            "compose.picture_unusable", "that is not a picture the page can use"
        ),
        "wide": lambda: Invalid(
            "compose.picture_too_wide",
            "pictures are at most {max} px on a side",
            max=MAX_PICTURE_SIDE,
        ),
    },
}


def decoded_picture(data: bytes, area: Literal["pack", "compose"]) -> Image.Image:
    """An uploaded picture as RGBA, refused (``<area>.picture_*``) when it is too large, not a
    picture, or too wide."""
    refuse = _REFUSALS[area]
    if len(data) > MAX_PICTURE_BYTES:
        raise refuse["large"]()
    try:
        with Image.open(BytesIO(data)) as opened:
            picture = opened.convert("RGBA")
    except Exception as error:  # PIL raises many kinds for a file that is not a picture
        raise refuse["unusable"]() from error
    if max(picture.size) > MAX_PICTURE_SIDE:
        raise refuse["wide"]()
    return picture


# sprite-packer's own grammar for ``--cell`` and ``--background``, its complaint an ``Invalid``.
parse_cell = invalid_on(ParseError)(parsing.parse_cell)
parse_color = invalid_on(ParseError)(parsing.parse_color)
# A grid, a cell or a width the frames do not fit, said the same way.
pack = invalid_on(ParseError)(pack_sources)
write_sheet = invalid_on(ParseError)(write_packed)


@dataclass(frozen=True)
class PackSettings:
    """One set of page knobs, checked and split into library calls."""

    layout: dict  # kwargs for sprite_packer.pack
    trim: bool
    background: tuple[int, int, int, int] | None
    # What a save also writes for game engines (sprite_packer.engines); they
    # describe the sheet's named animations.
    exports: tuple[str, ...] = ()
    # Pixel snap (sprite_packer.pixelsnap): None leaves the frames as they are.
    pixel_size: int | str | None = None
    colors: int | None = None
    keep_size: bool = False
    # Carry the folder's anchors (pivot, boxes, points) into the atlas, a pivot for every frame.
    frame_data: bool = False
    # Other frame sets on the sheet, in their order: (set, its animation's name); a picture is
    # named ``picture:<name>``.
    sets: tuple[tuple[str, str], ...] = ()
    # What the open set's own animation is called when other sets join it; None names it after the set.
    own_animation: str | None = None
    # Where the open set's frames sit among the sets: 0 first, len(sets) last.
    own_at: int = 0
    # Sets whose frames sit on the sheet in another order: (set, its file names in that order).
    frame_order: tuple[tuple[str, tuple[str, ...]], ...] = ()
    # Frames taken off the sheet, each set's by file name: they stay in their set, off this sheet.
    left_out: tuple[tuple[str, tuple[str, ...]], ...] = ()

    def order_of(self, name: str) -> tuple[str, ...]:
        return next((files for set_name, files in self.frame_order if set_name == name), ())

    def left_out_of(self, name: str) -> tuple[str, ...]:
        return next((files for set_name, files in self.left_out if set_name == name), ())

    @property
    def snap_key(self) -> tuple:
        return (self.pixel_size, self.colors, self.keep_size)


def _exports(knobs: dict) -> tuple[str, ...]:
    chosen = knobs.get("exports") or []
    if not isinstance(chosen, list) or not all(isinstance(e, str) for e in chosen):
        raise Invalid(
            "pack.engine_unknown",
            "exports must be among {allowed}, not {value!r}",
            allowed=", ".join(ENGINES),
            value=chosen,
        )
    for engine in chosen:
        if engine not in ENGINES:
            raise Invalid(
                "pack.engine_unknown",
                "exports must be among {allowed}, not {value!r}",
                allowed=", ".join(ENGINES),
                value=engine,
            )
    return tuple(dict.fromkeys(chosen))


def _pixel_size(knobs: dict) -> int | str | None:
    if not knobs.get("pixel_snap"):
        return None
    value = knobs.get("pixel_size", "auto")
    if value in (None, "", "auto"):
        return "auto"
    return whole(value, "pixel size", minimum=1)


def _colors(knobs: dict) -> int | None:
    if knobs.get("colors") in (None, ""):
        return None
    number = whole(knobs["colors"], "colors", minimum=1)
    if number > 256:
        raise Invalid("pack.colors_too_many", "colors must be {max} or fewer", max=256)
    return number


def _member(row: object) -> str | None:
    """A row's set (a picture's as ``picture:<name>``), or None when it names neither."""
    if not isinstance(row, dict):
        return None
    for key, prefix in (("set", ""), ("picture", PICTURE)):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return prefix + value.strip()
    return None


def _joined_sets(knobs: dict) -> tuple[tuple[str, str], ...]:
    """The sets (and pictures) joining the open one, each with the name of the animation it
    brings: its own name unless the row gives one."""
    # Imported here: animate imports this module.
    from .animate import clean_name

    chosen = knobs.get("sets") or []
    if not isinstance(chosen, list) or not all(_member(row) for row in chosen):
        raise Invalid(
            "pack.sets_malformed",
            "sets must be a list of rows, each naming a set and its animation",
        )
    if len(chosen) > MAX_JOINED:
        raise Invalid("pack.sets_too_many", "at most {max} sets join one sheet", max=MAX_JOINED)
    joined = []
    for row in chosen:
        name = _member(row)
        joined.append((name, clean_name(row.get("animation") or name.removeprefix(PICTURE))))
    names = [name for name, _ in joined]
    twice = next((name for name in names if names.count(name) > 1), None)
    if twice:
        raise Invalid("pack.set_twice", "{set} is on the sheet twice", set=twice)
    return tuple(joined)


def pack_settings(knobs: dict) -> PackSettings:
    """Turn the page's knobs into packer arguments, or raise why not."""
    mode = str(knobs.get("mode") or "grid")
    if mode not in MODES:
        raise Invalid(
            "pack.mode_unknown", "mode must be one of {allowed}", allowed=", ".join(MODES)
        )

    cell = parse_cell(str(knobs["cell"])) if knobs.get("cell") else None
    return PackSettings(
        layout={
            "mode": mode,
            "columns": maybe_whole(knobs, "columns", minimum=1),
            "rows": maybe_whole(knobs, "rows", minimum=1),
            "cell": cell,
            "padding": whole(knobs.get("padding", 0), "padding", minimum=0),
            "margin": whole(knobs.get("margin", 0), "margin", minimum=0),
            "max_width": whole(knobs.get("max_width", DEFAULT_MAX_WIDTH), "max_width", minimum=1),
            "pot": bool(knobs.get("pot")),
            "square": bool(knobs.get("square")),
        },
        trim=bool(knobs.get("trim")),
        background=parse_color(str(knobs.get("background") or "none")),
        exports=_exports(knobs),
        pixel_size=_pixel_size(knobs),
        colors=_colors(knobs) if knobs.get("pixel_snap") else None,
        keep_size=bool(knobs.get("keep_size")) and bool(knobs.get("pixel_snap")),
        frame_data=bool(knobs.get("frame_data")),
        sets=(joined := _joined_sets(knobs)),
        own_animation=_own_animation(knobs),
        own_at=_own_at(knobs, len(joined)),
        frame_order=_frame_order(knobs),
        left_out=_left_out(knobs),
    )


def _frame_order(knobs: dict) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """``frame_order``: {set: [its file names, in the order they sit on the sheet]}."""
    chosen = knobs.get("frame_order") or {}
    if not isinstance(chosen, dict) or not all(
        isinstance(files, list) and all(isinstance(f, str) and f for f in files)
        for files in chosen.values()
    ):
        raise Invalid(
            "pack.order_malformed",
            "frame_order must name each set's frames by their file names, in the order wanted",
        )
    return tuple((name, tuple(dict.fromkeys(files))) for name, files in chosen.items() if files)


def _left_out(knobs: Mapping[str, object]) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """``left_out``: {set: [the file names of its frames taken off the sheet]}."""
    chosen = knobs.get("left_out") or {}
    if not isinstance(chosen, dict) or not all(
        isinstance(files, list) and all(isinstance(f, str) and f for f in files)
        for files in chosen.values()
    ):
        raise Invalid(
            "pack.left_out_malformed",
            "left_out must name each set's frames taken off the sheet by their file names",
        )
    return tuple((name, tuple(sorted(set(files)))) for name, files in chosen.items() if files)


def ordered(found: list[Path], order: tuple[str, ...] | list[str]) -> list[Path]:
    """``found`` with the files ``order`` names first, in its order, then the rest as they were."""
    if not order:
        return list(found)
    by_name = {path.name: path for path in found}
    first = [by_name[name] for name in order if name in by_name]
    taken = set(first)
    return first + [path for path in found if path not in taken]


def picture_name(file_name: str) -> str:
    """What a picture is kept as: its file's stem, in the letters an animation's name may use."""
    stem = _PICTURE_NAME.sub("-", Path(file_name).stem).strip(" .-")[:48].strip(" .-")
    return stem if stem and stem[0].isalnum() else "picture"


def _own_at(knobs: dict, joined: int) -> int:
    """Where the open set's frames sit among the joined sets' (0: first)."""
    if knobs.get("own_at") in (None, ""):
        return 0
    at = whole(knobs["own_at"], "own_at", minimum=0)
    if at > joined:
        raise Invalid(
            "pack.own_at_outside",
            "own_at must be from 0 to {max}, the number of sets joining the sheet",
            max=joined,
        )
    return at


def _own_animation(knobs: dict) -> str | None:
    from .animate import clean_name

    return clean_name(knobs["own_animation"]) if knobs.get("own_animation") else None


def _stamped(paths: list[Path]) -> tuple:
    """``paths`` with each one's size and time: a frame written over under its name (an edit saved
    in another set that joins this sheet) is another key, so it is loaded again."""
    stamped = []
    for path in paths:
        try:
            stat = path.stat()
        except OSError:
            stamped.append((path, None, None))
            continue
        stamped.append((path, stat.st_size, stat.st_mtime_ns))
    return tuple(stamped)


class PackStage:
    """A folder of images as sprite-packer sees it, re-laid on demand."""

    def __init__(
        self,
        folder: str | Path,
        *,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        pictures: str | Path | None = None,
        name: str | None = None,
    ) -> None:
        self.folder = Path(folder)
        # The set's name: the folder is one of its versions, whose name is a number (versions.py).
        self.name = name or self.folder.name
        self.recursive = recursive
        self.sort = sort
        self.force = force
        # Where the single pictures put on the sheet are kept; None keeps none.
        self.pictures = Path(pictures) if pictures else None
        self.paths = find_images(folder, recursive=recursive, sort=sort)
        self._sources: dict[tuple, list[Source]] = {}
        self._snapped: dict[tuple, dict | None] = {}
        self._measured: dict[tuple, list[Measure]] = {}

    @property
    def count(self) -> int:
        """How many images the stage will pack."""
        return len(self.paths)

    def keep_picture(self, file_name: str, data: bytes) -> dict:
        """Keep one picture to put on the sheet, as a PNG named after ``file_name``. A picture kept
        under that name with other pixels takes the next free one (``fireball-2``); the same
        pixels answer the name they already have."""
        if self.pictures is None:
            raise Invalid("pack.no_picture_store", "this host cannot keep pictures for a sheet")
        picture = decoded_picture(data, "pack")
        buffer = BytesIO()
        picture.save(buffer, "PNG")
        png = buffer.getvalue()
        stem = picture_name(file_name)
        name, n = stem, 1
        while (target := self.pictures / f"{name}.png").is_file():
            if target.read_bytes() == png:
                return {"picture": name, "width": picture.width, "height": picture.height}
            n += 1
            name = f"{stem}-{n}"
        write_atomic_bytes(target, png)
        return {"picture": name, "width": picture.width, "height": picture.height}

    def picture_file(self, name: str) -> Path:
        """A kept picture's file; Missing when there is none by that name."""
        bare = name and name == Path(name).name and name not in (".", "..") and "\\" not in name
        target = self.pictures / f"{name}.png" if self.pictures and bare else None
        if target is None or not target.is_file():
            raise Missing(
                "pack.no_such_picture",
                "there is no picture {picture} kept for this sheet",
                picture=name,
            )
        return target

    def spans(
        self, settings: PackSettings, layers: Layers | None = None
    ) -> tuple[list[Path], list[dict]]:
        """Every frame the sheet packs, and where each set's frames sit on it: each joined set's
        (or picture's) in the order given, the open set's at ``own_at`` among them (``layers``
        says where the joined ones are), each set's frames in its ``frame_order``. A span's
        ``files`` are its frames' file names, in the sheet's order; ``order`` is kept only while
        that is not the files' own."""
        rows = []
        for name, animation in settings.sets:
            if name.startswith(PICTURE):
                picture = name.removeprefix(PICTURE)
                file = self.picture_file(picture)
                span = {"set": name, "picture": picture, "animation": animation}
                rows.append(({**span, "folder": str(file.parent)}, [file]))
                continue
            try:
                if layers is None:
                    raise KeyError(name)
                folder = Path(layers.folder(name))
            except KeyError:
                raise Missing("pack.no_such_set", "there is no frame set {set}", set=name) from None
            if folder.resolve() == self.folder.resolve():
                raise Invalid("pack.set_twice", "{set} is on the sheet twice", set=name)
            found = find_images(folder, recursive=self.recursive, sort=self.sort)
            if not found:
                raise Invalid("pack.set_empty", "{set} has no frames to pack", set=name)
            rows.append(({"set": name, "animation": animation, "folder": str(folder)}, found))
        own = {
            "set": self.name,
            "animation": settings.own_animation or self.name,
            "folder": str(self.folder),
        }
        rows.insert(min(settings.own_at, len(rows)), (own, list(self.paths)))
        paths: list[Path] = []
        spans = []
        for span, found in rows:
            off = set(settings.left_out_of(span["set"]))
            placed = [
                p for p in ordered(found, settings.order_of(span["set"])) if p.name not in off
            ]
            if not placed:
                raise Invalid(
                    "pack.all_left_out", "every frame of {set} is off the sheet", set=span["set"]
                )
            gone = sorted(p.name for p in found if p.name in off)
            kept = [p for p in found if p.name not in off]
            files = [path.name for path in placed]
            spans.append(
                {
                    **span,
                    "own": span is own,
                    "first": len(paths),
                    "count": len(placed),
                    "files": files,
                    **({"order": files} if placed != kept else {}),
                    **({"left_out": gone} if gone else {}),
                }
            )
            paths += placed
        names = [span["animation"] for span in spans]
        twice = next((name for name in names if names.count(name) > 1), None)
        if twice:
            raise Invalid(
                "pack.animation_twice", "two sets bring an animation called {name}", name=twice
            )
        return paths, spans

    def sources(
        self,
        *,
        trim: bool,
        snap: tuple = (None, None, False),
        paths: list[Path] | None = None,
    ) -> list[Source]:
        """Every image loaded once, cached per trim and pixel-snap setting and per the frames on
        the sheet as they are on disk (other sets may join it, and be edited meanwhile)."""
        paths = self.paths if paths is None else paths
        frames = _stamped(paths)
        key = (trim, *snap, frames)
        cached = self._sources.get(key)
        if cached is None:
            self._forget_other_joins(frames)
            pixel_size, colors, keep_size = snap
            if pixel_size is None and not colors:
                cached, info = [load(path, trim=trim) for path in paths], None
            else:
                # Snapped from the untrimmed frames; trimming comes after, on the new pixels.
                plain = self.sources(trim=False, paths=paths)
                cached, info = snap_sources(
                    plain, pixel_size=pixel_size, colors=colors, keep_size=keep_size, trim=trim
                )
            self._sources[key] = cached
            self._snapped[key] = info
            if info is not None:
                self._forget_old_snaps(key)
        return cached

    def _forget_other_joins(self, frames: tuple) -> None:
        """Keep the open set's own frames and one choice of joined sets, the latest."""
        own = _stamped(self.paths)
        for key in [k for k in self._sources if k[-1] not in (own, frames)]:
            del self._sources[key]
            del self._snapped[key]

    def _forget_old_snaps(self, newest: tuple) -> None:
        snapped = [k for k in self._sources if self._snapped.get(k) is not None and k != newest]
        for key in snapped[: max(0, len(snapped) - (SNAPPED_KEPT - 1))]:
            del self._sources[key]
            del self._snapped[key]

    def _settled(
        self, knobs: dict, layers: Layers | None = None
    ) -> tuple[PackSettings, list[Source], dict | None, list[dict]]:
        settings = pack_settings(knobs)
        paths, spans = self.spans(settings, layers)
        sources = self.sources(trim=settings.trim, snap=settings.snap_key, paths=paths)
        snapped = self._snapped.get((settings.trim, *settings.snap_key, _stamped(paths)))
        return settings, sources, snapped, spans

    def frame_data(self, settings: PackSettings) -> dict[str, dict] | None:
        """Each frame's anchors as the atlas carries them, or None when the knob is off.

        Anchors sit on the frames as they are, so pixel snap (which resizes them) cannot share a
        save with them; nor can other sets, whose frames are named as the open set's are.
        """
        if not settings.frame_data:
            return None
        if settings.pixel_size is not None or settings.colors:
            raise Invalid(
                "pack.data_with_snap",
                "frame data sits on the frames as they are; turn pixel snap off to write it",
            )
        if settings.sets:
            raise Invalid(
                "pack.data_with_sets",
                "frame data is written for one set's frames; take the other sets off the sheet "
                "to write it",
            )
        frames = [(source.path.stem, source.source_size) for source in self.sources(trim=False)]
        return anchor_marks.frame_data(anchor_marks.read(self.folder), frames)

    def drift(self, flag: int = DEFAULT_FLAG) -> dict:
        """The frames whose character is more than ``flag`` percent off the set's median height."""
        key = _stamped(self.paths)
        if key not in self._measured:
            self._measured = {
                key: [measure(s.image, max_side=320) for s in self.sources(trim=False)]
            }
        found = self._measured[key]
        median = median_height(found)
        off = []
        for index, (path, item) in enumerate(zip(self.paths, found)):
            if item.height and median and abs(item.height - median) * 100 > flag * median:
                off.append(
                    {"index": index, "name": path.stem, "height": item.height, "median": median}
                )
        return {"median": median, "flag": flag, "off": off}

    def layout(self, knobs: dict, layers: Layers | None = None) -> dict:
        """The atlas as the page sees it: the shape, every frame's box, and where each set's
        frames sit."""
        settings, sources, snapped, spans = self._settled(knobs, layers)
        placed = pack(sources, **settings.layout)
        atlas = build_atlas(
            sources,
            placed,
            sheet_file=self.name + ".png",
            input_dir=self.folder,
            settings={"knobs": knobs},
            frame_data=self.frame_data(settings),
        )
        if snapped is not None:
            atlas["pixel_snap"] = snapped
        if settings.frame_data:
            atlas["drift"] = self.drift()
        atlas["sets"] = [_public(span) for span in spans]
        return atlas

    def preview(self, knobs: dict, layers: Layers | None = None) -> bytes:
        """The composed sheet as PNG, downscaled to fit the page."""
        settings, sources, _, _ = self._settled(knobs, layers)
        placed = pack(sources, **settings.layout)
        sheet = compose(sources, placed, background=settings.background)
        if sheet.width > PREVIEW_MAX_WIDTH:
            height = max(1, round(sheet.height * PREVIEW_MAX_WIDTH / sheet.width))
            sheet = sheet.resize((PREVIEW_MAX_WIDTH, height), Image.BILINEAR)
        buffer = BytesIO()
        # PNG keeps transparency, so the page shows the sheet as it will be.
        sheet.save(buffer, "PNG")
        return buffer.getvalue()

    def snap_preview(self, knobs: dict, index: int = 0, *, height: int = 256) -> bytes:
        """One frame before and after pixel snap, side by side, as PNG.

        Both halves are drawn ``height`` tall, the snapped one with nearest
        neighbour so its new pixels show as the squares they are.
        """
        settings = pack_settings(knobs)
        if not self.paths:
            raise Invalid("pack.nothing_to_preview", "there are no frames to preview")
        index = max(0, min(int(index), len(self.paths) - 1))
        before = self.sources(trim=False)[index].image
        after = self.sources(trim=False, snap=settings.snap_key)[index].image
        scale_b = height / max(1, before.height)
        scale_a = height / max(1, after.height)
        left = before.resize((max(1, round(before.width * scale_b)), height), Image.BILINEAR)
        right = after.resize((max(1, round(after.width * scale_a)), height), Image.NEAREST)
        gap = 8
        pair = Image.new("RGBA", (left.width + gap + right.width, height), (0, 0, 0, 0))
        pair.alpha_composite(left, (0, 0))
        pair.alpha_composite(right, (left.width + gap, 0))
        buffer = BytesIO()
        pair.save(buffer, "PNG")
        return buffer.getvalue()

    def save(
        self,
        knobs: dict,
        output: str | Path,
        *,
        force: bool | None = None,
        animations: list[dict] | None = None,
        layers: Layers | None = None,
    ) -> dict:
        """Pack and write the sheet and atlas, as pack-sprites would.

        The atlas keeps the animations of the one it replaces (less the frames gone; a frame
        moves with its set), unless ``animations`` gives them. With other sets on the sheet, a
        set the sheet has no animation for gets one playing its frames in order."""
        settings = pack_settings(knobs)
        paths, spans = self.spans(settings, layers)
        joined = len(spans) > 1
        # A sheet of one set in another order keeps its span too: the order lives there.
        spelled = joined or any("order" in span or "left_out" in span for span in spans)
        output = Path(output)
        force = self.force if force is None else force
        if not force:
            for path in [output, *(export_path(output, e) for e in settings.exports)]:
                if path.exists():
                    raise Exists(
                        "save.exists",
                        "{path} already exists; save with overwrite on to replace it",
                        path=path,
                    )
        if animations is None:
            kept, changed = carried_animations(output.with_suffix(".json"), spans)
            if joined:
                kept = kept + set_animations_for(spans, [a for a in kept if not a.get("flip_of")])
        else:
            kept, changed = animations, []
        # A flip's frames are copies made after packing, from its source's.
        flips = any(a.get("flip_of") for a in kept)
        manifest = write_sheet(
            self.folder,
            output,
            recursive=self.recursive,
            sort=self.sort,
            trim=settings.trim,
            background=settings.background,
            exports=settings.exports,
            animations=[a for a in kept if not a.get("flip_of")],
            pixel_size=settings.pixel_size,
            colors=settings.colors,
            keep_size=settings.keep_size,
            frame_data=self.frame_data(settings),
            paths=paths if spelled else None,
            **settings.layout,
        )
        if spelled:
            manifest["sets"] = [_saved(span) for span in spans]
            write_json(output.with_suffix(".json"), manifest)
        if flips:
            from .animate import reflipped  # animate imports this module

            atlas_file = output.with_suffix(".json")
            manifest = set_animations(atlas_file, reflipped(atlas_file, kept))
        return {**manifest, "animations_changed": changed}


def _public(span: dict) -> dict:
    """A set's place on the sheet as the page is told it, without where its frames are on disk:
    a picture's name and an order the frames were put in come along when it has them."""
    return {
        **{key: span[key] for key in ("set", "animation", "first", "count", "own")},
        **{key: span[key] for key in ("picture", "order", "left_out") if key in span},
    }


def _saved(span: dict) -> dict:
    """A set's place as the atlas keeps it: its files' names are the atlas's frames already."""
    return {key: value for key, value in span.items() if key != "files"}


def marked(spans: list[dict]) -> list[dict]:
    """``spans`` with the open set's marked ``own``. A sheet saved before the open set could move
    marks none: its first is the open set's."""
    if any(span.get("own") for span in spans):
        return [{**span, "own": bool(span.get("own"))} for span in spans]
    return [{**span, "own": at == 0} for at, span in enumerate(spans)]


def own_span(spans: list[dict]) -> dict:
    """The open set's place among ``spans``."""
    return next(span for span in marked(spans) if span["own"])


def sheet_sets(atlas_file: Path) -> list[dict]:
    """Where each set's frames sit on a saved sheet, in the sheet's order, the open set's marked
    ``own``: [] for a sheet of one set (or none)."""
    try:
        atlas = json.loads(Path(atlas_file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [_public(span) for span in marked(atlas.get("sets") or [])]


def packed_from(sheet: Path) -> Path | None:
    """The folder of frames a saved sheet was packed from, as its atlas names it (``source.dir``,
    from where the atlas is); None when there is no atlas, or it names none."""
    try:
        atlas = json.loads(sheet.with_suffix(".json").read_text(encoding="utf-8"))
        named = atlas["source"]["dir"]
        return (sheet.parent / named).resolve() if isinstance(named, str) and named else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def set_animations_for(spans: list[dict], kept: list[dict]) -> list[dict]:
    """An animation for each set on the sheet that has none: its frames in order at the engine
    files' default speed, looping. A set has one when the sheet has an animation by its name;
    the open set also when a kept animation plays only its frames."""
    names = {a["name"] for a in kept}
    own = own_span(spans)
    own_played = any(
        all(own["first"] <= i < own["first"] + own["count"] for i in a["frames"]) for a in kept
    )
    made = []
    for span in spans:
        if span["animation"] in names or (span["set"] == own["set"] and own_played):
            continue
        whole = whole_sheet(span["count"], span["animation"], fps=DEFAULT_FPS)
        made.append({**whole, "frames": [span["first"] + i for i in whole["frames"]]})
        names.add(span["animation"])
    return made


def carried_animations(atlas_file: Path, spans: list[dict]) -> tuple[list[dict], list[str]]:
    """The animations a sheet packed again over ``atlas_file`` keeps, now that its sets sit at
    ``spans``, and the names of those that lost frames (or went, having none left).

    A frame moves with its set. When every file the set has now was on the sheet before
    (``spans``' ``files``: the same files, or some taken out of the set or left off the sheet), a
    frame moves with its picture, wherever ``frame_order`` put it, and a frame whose file is gone
    drops out, so nothing after it shifts by one; otherwise a set's n-th frame is its n-th on the
    new sheet while it has that many. The frames an animation was made of (its knobs' ``frames``)
    move with them, and the positions its knobs count in them (``runs``, ``holds``, ``repeats``,
    ``durations``) follow, so it opens again as it plays. A sheet saved before sets could join it
    (no ``sets``) is the open set's alone."""
    try:
        atlas = json.loads(atlas_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], []
    count = packed_count(atlas)
    old_spans = atlas.get("sets") or [{"set": own_span(spans)["set"], "first": 0, "count": count}]
    moved = _moves(old_spans, atlas.get("frames") or [], spans)
    kept, changed = [], []
    for animation in atlas.get("animations") or []:
        if animation.get("flip_of"):
            # Played on copies of its source's frames, made again once the sheet is packed.
            kept.append(animation)
            continue
        pairs = [
            (moved[i], ms)
            for i, ms in zip(animation["frames"], animation["durations"])
            if i in moved
        ]
        if len(pairs) < len(animation["frames"]):
            changed.append(animation["name"])
        if pairs:
            frames, durations = (list(column) for column in zip(*pairs))
            kept.append(
                {
                    **animation,
                    "frames": frames,
                    "durations": durations,
                    **_moved_knobs(animation, moved, count),
                }
            )
    return kept, changed


def _moves(old_spans: list[dict], frames: list[dict], spans: list[dict]) -> dict[int, int]:
    """Where each frame of the old sheet is on the new one (a frame gone is left out)."""
    now = {span["set"]: span for span in spans}
    moved: dict[int, int] = {}
    for span in old_spans:
        new = now.get(span["set"])
        if new is None:
            continue
        at = range(span["first"], span["first"] + span["count"])
        was = [frames[i].get("file") if i < len(frames) else None for i in at]
        files = new.get("files")
        if files and None not in was and set(files) <= set(was):
            place = {name: k for k, name in enumerate(files)}
            moved.update(
                {i: new["first"] + place[name] for i, name in zip(at, was) if name in place}
            )
            continue
        for k in range(min(span["count"], new["count"])):
            moved[span["first"] + k] = new["first"] + k
    return moved


def _moved_knobs(animation: dict, moved: dict[int, int], count: int) -> dict:
    """The knobs an animation was made with, their ``frames`` moved with the sheet's frames; none
    to change when it has no knobs, or plays the whole sheet in a sheet that did not move. When
    frames went, the positions the knobs count in ``frames`` follow the ones kept."""
    knobs = animation.get("knobs")
    if not isinstance(knobs, dict):
        return {}
    base = knobs.get("frames") or list(range(count))
    kept = [p for p, i in enumerate(base) if isinstance(i, int) and i in moved]
    frames = [moved[base[p]] for p in kept]
    if frames == base:
        return {}
    knobs = {**knobs, "frames": frames}
    if len(kept) < len(base):
        knobs.update(moved_positions(knobs, kept, len(base)))
    return {"knobs": knobs}


# One hold or repeat as the page keeps it: ``3=200`` or ``4-7=200`` (``first=``, ``last=`` stay).
_AT = re.compile(r"^\s*(\d+)(?:\s*-\s*(\d+))?\s*=\s*(\d+)\s*$")


def _span_kept(start: int, end: int, place: dict[int, int]) -> tuple[int, int] | None:
    """Where the positions ``start`` to ``end`` are once some went: the first and last of them
    kept, or None when none was."""
    now = [place[p] for p in range(start, end + 1) if p in place]
    return (now[0], now[-1]) if now else None


def _moved_texts(texts: list[object], place: dict[int, int]) -> list[object]:
    """Holds or repeats (``3=200``, ``4-7=2``) at the positions kept; one on none kept goes."""
    out: list[object] = []
    for text in texts:
        match = _AT.match(str(text))
        if not match:
            out.append(text)
            continue
        start = int(match.group(1))
        end = int(match.group(2) or start)
        span = _span_kept(start, end, place)
        if span is not None:
            at = str(span[0]) if span[0] == span[1] else f"{span[0]}-{span[1]}"
            out.append(f"{at}={match.group(3)}")
    return out


def _moved_runs(runs: list[object], place: dict[int, int]) -> list[object]:
    """Runs over the positions kept; a run none of whose frames is kept goes."""
    out: list[object] = []
    for run in runs:
        if not isinstance(run, dict) or not all(
            isinstance(run.get(k), int) for k in ("start", "end")
        ):
            out.append(run)
            continue
        span = _span_kept(run["start"], run["end"], place)
        if span is not None:
            out.append({**run, "start": span[0], "end": span[1]})
    return out


def _moved_durations(durations: object, kept: list[int], count: int) -> object:
    """A milliseconds for each frame, the kept frames' only; left as it is when it is not one
    for each."""
    try:
        each = parse_durations(str(durations))
    except ValueError:
        return durations
    if len(each) != count:
        return durations
    return ",".join(str(each[p]) for p in kept)


def moved_positions(knobs: Mapping[str, object], kept: list[int], count: int) -> dict[str, object]:
    """The knobs that count positions in an animation's ``count`` frames (``runs``, ``holds``,
    ``repeats``, ``durations``), once only the positions ``kept`` (in order) are left: each moves
    to where its frames are now, a range shrinks to the frames of it kept, and one with none kept
    goes. Knobs it does not have stay out."""
    place = {old: new for new, old in enumerate(kept)}
    out: dict[str, object] = {}
    runs = knobs.get("runs")
    if isinstance(runs, list):
        out["runs"] = _moved_runs(runs, place)
    for key in ("holds", "repeats"):
        texts = knobs.get(key)
        if isinstance(texts, list):
            out[key] = _moved_texts(texts, place)
    if knobs.get("durations") not in (None, ""):
        out["durations"] = _moved_durations(knobs["durations"], kept, count)
    return out
