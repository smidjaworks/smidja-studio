"""The pack stage: sprite-packer's packer, with the sheet drawn as you turn it.

Sources are loaded once per trim setting and cached, so turning a layout knob
after that is pure geometry. A preview composites the real sheet and
downscales it for the wire; a save runs sprite-packer's own writer, so the
sheet, atlas and manifest land exactly as ``pack-sprites`` would have written
them.

A sheet packed again keeps the named animations its atlas carried (they are
made on the animate stage), less any frame the new sheet no longer has.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor

from sprite_packer import (
    ENGINES,
    Source,
    build_atlas,
    compose,
    export_path,
    find_images,
    load,
    pack,
    snap_sources,
    write_sheet,
)
from sprite_packer.layout import DEFAULT_MAX_WIDTH

from . import anchors as anchor_marks
from .refusals import Exists, Invalid
from .size import DEFAULT_FLAG, Measure, measure, median_height

# The preview is a picture to look at, not pixels to ship, so it never needs
# to be wider than a screen comfortably shows.
PREVIEW_MAX_WIDTH = 1280

# Snapped source sets kept at once. Every pixel size or colour count typed makes a new
# one; the layout and the before/after preview want the latest two, nothing older.
SNAPPED_KEPT = 2

MODES = ("grid", "packed")

_CELL = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)


def parse_cell(value: str) -> tuple[int, int]:
    """Read a ``64x64`` cell size.

    sprite-packer keeps this in its own cli, which is not the surface a
    library caller is meant to import, so the grammar lives here too.
    """
    match = _CELL.match(value.strip())
    if not match:
        raise Invalid(
            "pack.cell_malformed", "cell must look like 64x64, not {value!r}", value=value
        )
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise Invalid("pack.cell_too_small", "cell must be at least 1x1")
    return width, height


def parse_color(value: str) -> tuple[int, int, int, int] | None:
    """Read a background colour, or None for transparent.

    The same grammar sprite-packer and animation-builder both accept: none, a
    hex code, a colour name, or r,g,b[,a]. It lives here once because both of
    the workbench's other knob panels want it.
    """
    value = value.strip()
    if value.lower() in ("none", "transparent", ""):
        return None

    if "," in value:
        try:
            parts = [int(p) for p in value.split(",")]
        except ValueError:
            raise Invalid("pack.not_a_colour", "not a colour: {value!r}", value=value) from None
        if len(parts) == 3:
            parts.append(255)
        if len(parts) != 4 or not all(0 <= p <= 255 for p in parts):
            raise Invalid("pack.not_a_colour", "not a colour: {value!r}", value=value)
        return tuple(parts)  # type: ignore[return-value]

    try:
        return ImageColor.getcolor(value, "RGBA")  # type: ignore[return-value]
    except ValueError:
        raise Invalid("pack.not_a_colour", "not a colour: {value!r}", value=value) from None


def _whole(value: object, name: str, *, minimum: int) -> int:
    """A whole number out of JSON, or a complaint in the tool's voice."""
    # bool is an int in Python, and True would quietly read as 1.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    if value != int(value):
        raise Invalid("pack.not_whole", "{field} must be a whole number", field=name)
    number = int(value)
    if number < minimum:
        raise Invalid("pack.below_minimum", "{field} must be >= {min}", field=name, min=minimum)
    return number


def _maybe_int(knobs: dict, name: str, *, minimum: int) -> int | None:
    if knobs.get(name) in (None, ""):
        return None
    return _whole(knobs[name], name, minimum=minimum)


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

    @property
    def snap_key(self) -> tuple:
        return (self.pixel_size, self.colors, self.keep_size)


def _exports(knobs: dict) -> tuple[str, ...]:
    chosen = knobs.get("exports") or []
    if not isinstance(chosen, list) or not all(isinstance(e, str) for e in chosen):
        raise TypeError("exports must be a list of engine names")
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
    return _whole(value, "pixel size", minimum=1)


def _colors(knobs: dict) -> int | None:
    if knobs.get("colors") in (None, ""):
        return None
    number = _whole(knobs["colors"], "colors", minimum=1)
    if number > 256:
        raise Invalid("pack.colors_too_many", "colors must be {max} or fewer", max=256)
    return number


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
            "columns": _maybe_int(knobs, "columns", minimum=1),
            "rows": _maybe_int(knobs, "rows", minimum=1),
            "cell": cell,
            "padding": _whole(knobs.get("padding", 0), "padding", minimum=0),
            "margin": _whole(knobs.get("margin", 0), "margin", minimum=0),
            "max_width": _whole(knobs.get("max_width", DEFAULT_MAX_WIDTH), "max_width", minimum=1),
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
    )


class PackStage:
    """A folder of images as sprite-packer sees it, re-laid on demand."""

    def __init__(
        self,
        folder: str | Path,
        *,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
    ) -> None:
        self.folder = Path(folder)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.paths = find_images(folder, recursive=recursive, sort=sort)
        self._sources: dict[tuple, list[Source]] = {}
        self._snapped: dict[tuple, dict | None] = {}
        self._measured: dict[tuple, list[Measure]] = {}

    @property
    def count(self) -> int:
        """How many images the stage will pack."""
        return len(self.paths)

    def sources(self, *, trim: bool, snap: tuple = (None, None, False)) -> list[Source]:
        """Every image loaded once, cached per trim and pixel-snap setting."""
        key = (trim, *snap)
        cached = self._sources.get(key)
        if cached is None:
            pixel_size, colors, keep_size = snap
            if pixel_size is None and not colors:
                cached, info = [load(path, trim=trim) for path in self.paths], None
            else:
                # Snapped from the untrimmed frames; trimming comes after, on the new pixels.
                plain = self.sources(trim=False)
                cached, info = snap_sources(
                    plain, pixel_size=pixel_size, colors=colors, keep_size=keep_size, trim=trim
                )
            self._sources[key] = cached
            self._snapped[key] = info
            if info is not None:
                self._forget_old_snaps(key)
        return cached

    def _forget_old_snaps(self, newest: tuple) -> None:
        snapped = [k for k in self._sources if self._snapped.get(k) is not None and k != newest]
        for key in snapped[: max(0, len(snapped) - (SNAPPED_KEPT - 1))]:
            del self._sources[key]
            del self._snapped[key]

    def _settled(self, knobs: dict) -> tuple[PackSettings, list[Source], dict | None]:
        settings = pack_settings(knobs)
        sources = self.sources(trim=settings.trim, snap=settings.snap_key)
        return settings, sources, self._snapped.get((settings.trim, *settings.snap_key))

    def frame_data(self, settings: PackSettings) -> dict[str, dict] | None:
        """Each frame's anchors as the atlas carries them, or None when the knob is off.

        Anchors sit on the frames as they are, so pixel snap (which resizes them) cannot share a
        save with them.
        """
        if not settings.frame_data:
            return None
        if settings.pixel_size is not None or settings.colors:
            raise Invalid(
                "pack.data_with_snap",
                "frame data sits on the frames as they are; turn pixel snap off to write it",
            )
        frames = [(source.path.stem, source.source_size) for source in self.sources(trim=False)]
        return anchor_marks.frame_data(anchor_marks.read(self.folder), frames)

    def drift(self, flag: int = DEFAULT_FLAG) -> dict:
        """The frames whose character is more than ``flag`` percent off the set's median height."""
        key = tuple(str(path) for path in self.paths)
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

    def layout(self, knobs: dict) -> dict:
        """The atlas as the page sees it: the shape, and every frame's box."""
        settings, sources, snapped = self._settled(knobs)
        placed = pack(sources, **settings.layout)
        atlas = build_atlas(
            sources,
            placed,
            sheet_file=self.folder.name + ".png",
            input_dir=self.folder,
            settings={"knobs": knobs},
            frame_data=self.frame_data(settings),
        )
        if snapped is not None:
            atlas["pixel_snap"] = snapped
        if settings.frame_data:
            atlas["drift"] = self.drift()
        return atlas

    def preview(self, knobs: dict) -> bytes:
        """The composed sheet as PNG, downscaled to fit the page."""
        settings, sources, _ = self._settled(knobs)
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
    ) -> dict:
        """Pack and write the sheet and atlas, as pack-sprites would.

        The atlas keeps the animations of the one it replaces (less the frames gone), unless
        ``animations`` gives them."""
        settings = pack_settings(knobs)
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
            kept, changed = kept_animations(output.with_suffix(".json"), len(self.paths))
        else:
            kept, changed = animations, []
        manifest = write_sheet(
            self.folder,
            output,
            recursive=self.recursive,
            sort=self.sort,
            trim=settings.trim,
            background=settings.background,
            exports=settings.exports,
            animations=kept,
            pixel_size=settings.pixel_size,
            colors=settings.colors,
            keep_size=settings.keep_size,
            frame_data=self.frame_data(settings),
            **settings.layout,
        )
        return {**manifest, "animations_changed": changed}


def kept_animations(atlas_file: Path, count: int) -> tuple[list[dict], list[str]]:
    """The animations a sheet packed again over ``atlas_file`` keeps, now that it has
    ``count`` frames, and the names of those that lost frames (or went, having none left)."""
    try:
        old = json.loads(atlas_file.read_text(encoding="utf-8")).get("animations") or []
    except (OSError, ValueError):
        return [], []
    kept, changed = [], []
    for animation in old:
        pairs = [(i, ms) for i, ms in zip(animation["frames"], animation["durations"]) if i < count]
        if len(pairs) < len(animation["frames"]):
            changed.append(animation["name"])
        if pairs:
            frames, durations = (list(column) for column in zip(*pairs))
            kept.append({**animation, "frames": frames, "durations": durations})
    return kept, changed
