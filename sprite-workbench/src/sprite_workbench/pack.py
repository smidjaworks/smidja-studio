"""The pack stage: sprite-packer's packer, with the sheet drawn as you turn it.

Sources are loaded once per trim setting and cached, so turning a layout knob
after that is pure geometry. A preview composites the real sheet and
downscales it for the wire; a save runs sprite-packer's own writer, so the
sheet, atlas and manifest land exactly as ``pack-sprites`` would have written
them.
"""

from __future__ import annotations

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
    write_sheet,
)
from sprite_packer.layout import DEFAULT_MAX_WIDTH

# The preview is a picture to look at, not pixels to ship, so it never needs
# to be wider than a screen comfortably shows.
PREVIEW_MAX_WIDTH = 1280

MODES = ("grid", "packed")

_CELL = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)


def parse_cell(value: str) -> tuple[int, int]:
    """Read a ``64x64`` cell size.

    sprite-packer keeps this in its own cli, which is not the surface a
    library caller is meant to import, so the grammar lives here too.
    """
    match = _CELL.match(value.strip())
    if not match:
        raise ValueError(f"cell must look like 64x64, not {value!r}")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise ValueError("cell must be at least 1x1")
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
            raise ValueError(f"not a colour: {value!r}") from None
        if len(parts) == 3:
            parts.append(255)
        if len(parts) != 4 or not all(0 <= p <= 255 for p in parts):
            raise ValueError(f"not a colour: {value!r}")
        return tuple(parts)  # type: ignore[return-value]

    try:
        return ImageColor.getcolor(value, "RGBA")  # type: ignore[return-value]
    except ValueError:
        raise ValueError(f"not a colour: {value!r}") from None


def _whole(value: object, name: str, *, minimum: int) -> int:
    """A whole number out of JSON, or a complaint in the tool's voice."""
    # bool is an int in Python, and True would quietly read as 1.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    if value != int(value):
        raise ValueError(f"{name} must be a whole number")
    number = int(value)
    if number < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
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
    # What a save also writes for game engines (sprite_packer.engines), and
    # the one animation those files describe.
    exports: tuple[str, ...] = ()
    animation: str | None = None
    fps: float = 12.0
    loop: bool = True


def _exports(knobs: dict) -> tuple[str, ...]:
    chosen = knobs.get("exports") or []
    if not isinstance(chosen, list) or not all(isinstance(e, str) for e in chosen):
        raise TypeError("exports must be a list of engine names")
    for engine in chosen:
        if engine not in ENGINES:
            raise ValueError(f"exports must be among {', '.join(ENGINES)}, not {engine!r}")
    return tuple(dict.fromkeys(chosen))


def _fps(knobs: dict) -> float:
    value = knobs.get("fps", 12)
    if value in (None, ""):
        return 12.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("fps must be a number")
    if not value > 0:
        raise ValueError("fps must be above 0")
    return float(value)


def pack_settings(knobs: dict) -> PackSettings:
    """Turn the page's knobs into packer arguments, or raise why not."""
    mode = str(knobs.get("mode") or "grid")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")

    cell = parse_cell(str(knobs["cell"])) if knobs.get("cell") else None
    return PackSettings(
        layout={
            "mode": mode,
            "columns": _maybe_int(knobs, "columns", minimum=1),
            "rows": _maybe_int(knobs, "rows", minimum=1),
            "cell": cell,
            "padding": _whole(knobs.get("padding", 0), "padding", minimum=0),
            "margin": _whole(knobs.get("margin", 0), "margin", minimum=0),
            "max_width": _whole(
                knobs.get("max_width", DEFAULT_MAX_WIDTH), "max_width", minimum=1
            ),
            "pot": bool(knobs.get("pot")),
            "square": bool(knobs.get("square")),
        },
        trim=bool(knobs.get("trim")),
        background=parse_color(str(knobs.get("background") or "none")),
        exports=_exports(knobs),
        animation=str(knobs.get("animation") or "").strip() or None,
        fps=_fps(knobs),
        loop=knobs.get("loop", True) is not False,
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
        self._sources: dict[bool, list[Source]] = {}

    @property
    def count(self) -> int:
        """How many images the stage will pack."""
        return len(self.paths)

    def sources(self, *, trim: bool) -> list[Source]:
        """Every image loaded once, cached per trim setting."""
        cached = self._sources.get(trim)
        if cached is None:
            cached = [load(path, trim=trim) for path in self.paths]
            self._sources[trim] = cached
        return cached

    def layout(self, knobs: dict) -> dict:
        """The atlas as the page sees it: the shape, and every frame's box."""
        settings = pack_settings(knobs)
        sources = self.sources(trim=settings.trim)
        placed = pack(sources, **settings.layout)
        return build_atlas(
            sources,
            placed,
            sheet_file=self.folder.name + ".png",
            input_dir=self.folder,
            settings={"knobs": knobs},
        )

    def preview(self, knobs: dict) -> bytes:
        """The composed sheet as PNG, downscaled to fit the page."""
        settings = pack_settings(knobs)
        sources = self.sources(trim=settings.trim)
        placed = pack(sources, **settings.layout)
        sheet = compose(sources, placed, background=settings.background)
        if sheet.width > PREVIEW_MAX_WIDTH:
            height = max(1, round(sheet.height * PREVIEW_MAX_WIDTH / sheet.width))
            sheet = sheet.resize((PREVIEW_MAX_WIDTH, height), Image.BILINEAR)
        buffer = BytesIO()
        # PNG keeps transparency, so the page shows the sheet as it will be.
        sheet.save(buffer, "PNG")
        return buffer.getvalue()

    def save(
        self, knobs: dict, output: str | Path, *, force: bool | None = None
    ) -> dict:
        """Pack and write the sheet and atlas, as pack-sprites would."""
        settings = pack_settings(knobs)
        output = Path(output)
        force = self.force if force is None else force
        if not force:
            for path in [output, *(export_path(output, e) for e in settings.exports)]:
                if path.exists():
                    raise FileExistsError(
                        f"{path} already exists; restart with --force to overwrite it"
                    )
        return write_sheet(
            self.folder,
            output,
            recursive=self.recursive,
            sort=self.sort,
            trim=settings.trim,
            background=settings.background,
            exports=settings.exports,
            animation=settings.animation,
            fps=settings.fps,
            loop=settings.loop,
            **settings.layout,
        )
