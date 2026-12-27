"""Turn a folder of images into a sheet and the atlas that describes it.

This is the glue: it loads the sources, asks :mod:`layout` where everything
goes, composites the pixels, and records the result. ``dry_run`` stops short of
the compositing step, so a shape can be tried out for the cost of reading the
image headers.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from PIL import Image

from . import anchors as anchor_marks
from .animations import check_animations, whole_sheet
from .engines import DEFAULT_FPS, ENGINES, export_path, write_exports
from .images import Source, find_images, load, trim_transparent
from .layout import DEFAULT_MAX_WIDTH, Layout, Sprite, expand, grid_layout, shelf_layout
from .paths import folder_seen_from
from .pixelsnap import snap_frames

MODES = ("grid", "packed")

TRANSPARENT = (0, 0, 0, 0)


def to_sprites(sources: list[Source]) -> list[Sprite]:
    """Describe each loaded image to the packer."""
    return [
        Sprite(
            width=source.image.width,
            height=source.image.height,
            cell_width=source.source_size[0],
            cell_height=source.source_size[1],
            offset_x=source.offset[0],
            offset_y=source.offset[1],
            name=source.path.name,
        )
        for source in sources
    ]


def pack(
    sources: list[Source],
    *,
    mode: str = "grid",
    columns: int | None = None,
    rows: int | None = None,
    cell: tuple[int, int] | None = None,
    padding: int = 0,
    margin: int = 0,
    max_width: int = DEFAULT_MAX_WIDTH,
    pot: bool = False,
    square: bool = False,
) -> Layout:
    """Choose an arrangement for the loaded sources."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")

    sprites = to_sprites(sources)
    if mode == "grid":
        layout = grid_layout(
            sprites,
            columns=columns,
            rows=rows,
            cell=cell,
            padding=padding,
            margin=margin,
        )
    else:
        layout = shelf_layout(sprites, max_width=max_width, padding=padding, margin=margin)

    if pot or square:
        layout = expand(layout, pot=pot, square=square)
    return layout


def compose(
    sources: list[Source],
    layout: Layout,
    *,
    background: tuple[int, int, int, int] | None = None,
) -> Image.Image:
    """Draw every sprite into a single RGBA image."""
    sheet = Image.new("RGBA", (layout.width, layout.height), background or TRANSPARENT)
    for source, box in zip(sources, layout.boxes):
        # alpha_composite rather than paste, so a sprite with soft edges blends
        # into an opaque background instead of punching a hole in it.
        sheet.alpha_composite(source.image, (box.x, box.y))
    return sheet


def snap_sources(
    sources: list[Source],
    *,
    pixel_size: int | str | None = None,
    colors: int | None = None,
    keep_size: bool = False,
    trim: bool = False,
) -> tuple[list[Source], dict | None]:
    """Put untrimmed sources back on their pixel grid, then trim if asked.

    ``pixel_size`` is the block size, ``"auto"`` to detect it, or None to leave
    the grid alone; ``colors`` gives every frame one shared palette of at most
    that many. Returns the sources and what was done (None when nothing was).
    Snapping comes before trimming so the crop lands on whole new pixels.
    """
    if pixel_size is None and not colors:
        if trim:
            return [_trimmed(s) for s in sources], None
        return sources, None
    size = None if pixel_size == "auto" else (int(pixel_size) if pixel_size else 1)
    frames, info = snap_frames(
        [s.image for s in sources], size=size, colors=colors, keep_size=keep_size
    )
    snapped = [
        Source(path=s.path, image=frame, source_size=frame.size, offset=(0, 0))
        for s, frame in zip(sources, frames)
    ]
    if trim:
        snapped = [_trimmed(s) for s in snapped]
    return snapped, info


def _trimmed(source: Source) -> Source:
    image, offset = trim_transparent(source.image)
    return Source(path=source.path, image=image, source_size=source.source_size, offset=offset)


def build_atlas(
    sources: list[Source],
    layout: Layout,
    *,
    sheet_file: str,
    input_dir: Path | None = None,
    atlas_dir: Path | None = None,
    settings: dict | None = None,
    frame_data: dict[str, dict] | None = None,
) -> dict:
    """Describe the sheet: its shape, the settings used, and every frame.

    ``source.dir`` names ``input_dir`` from ``atlas_dir`` (the folder the atlas is written
    to) when one is given, so a written atlas names no drive or home folder; absolute without
    one, or when no relative path reaches it (another drive).

    ``frame_data`` maps a frame's name (its file stem) to anything the caller wants kept with
    it -- pivots, hit boxes -- and lands under that frame's ``data``. A frame it does not
    name gets no ``data``.
    """
    frames = [
        {
            "name": source.name,
            "file": source.path.name,
            "index": box.index,
            "x": box.x,
            "y": box.y,
            "w": box.width,
            "h": box.height,
            "source": {
                "w": source.source_size[0],
                "h": source.source_size[1],
                "offset_x": source.offset[0],
                "offset_y": source.offset[1],
            },
        }
        for source, box in zip(sources, layout.boxes)
    ]
    if frame_data:
        for frame in frames:
            if frame["name"] in frame_data:
                frame["data"] = frame_data[frame["name"]]

    sheet = {
        "file": sheet_file,
        "width": layout.width,
        "height": layout.height,
        "layout": layout.mode,
    }
    if layout.mode == "grid":
        sheet["columns"] = layout.columns
        sheet["rows"] = layout.rows
        if layout.cell is not None:
            sheet["cell"] = {"width": layout.cell[0], "height": layout.cell[1]}

    return {
        "sheet": sheet,
        "source": {
            "dir": folder_seen_from(input_dir, atlas_dir) if input_dir else None,
            "count": len(frames),
        },
        "settings": settings or {},
        "occupancy": round(layout.occupancy, 4),
        "frames": frames,
    }


def _check_request(
    exports: Sequence[str],
    fps: float,
    resizing: bool,
    anchors: bool,
    frame_data: dict[str, dict] | None,
    recursive: bool,
) -> None:
    unknown = [e for e in exports if e not in ENGINES]
    if unknown:
        raise ValueError(f"engine must be one of {', '.join(ENGINES)}, not {unknown[0]!r}")
    if exports and not fps > 0:
        raise ValueError("fps must be above 0")
    if anchors and resizing:
        raise ValueError("anchors sit on the frames as they are; pixel snap resizes them")
    if anchors and frame_data is not None:
        raise ValueError("give frame_data or anchors, not both")
    if anchors and recursive:
        raise ValueError(
            "anchors name frames by file stem, which subfolders can share; pack recursively "
            "without anchors"
        )


def _load_sources(
    images: list[Path], trim: bool, on_progress: Callable[[int, int], None] | None
) -> list[Source]:
    sources = []
    for path in images:
        # A snapped frame is trimmed after snapping, on its new pixels.
        sources.append(load(path, trim=trim))
        if on_progress is not None:
            on_progress(len(sources), len(images))
    return sources


def _set_animations(
    manifest: dict,
    animations: list[dict] | None,
    exports: Sequence[str],
    output: Path,
    animation: str | None,
    fps: float,
    loop: bool,
) -> None:
    """Put the sheet's animations, and the engine files it lists, in the atlas."""
    if animations is not None:
        manifest["animations"] = check_animations(animations, len(manifest["frames"]))
    elif exports:
        manifest["animations"] = [
            whole_sheet(len(manifest["frames"]), animation or output.stem, fps=fps, loop=loop)
        ]
    if exports:
        manifest["exports"] = [
            {"engine": engine, "file": export_path(output, engine).name}
            for engine in dict.fromkeys(exports)
        ]


def refuse_a_picture_read(output: Path, read: Iterable[Path]) -> None:
    """The sheet never replaces a picture it is packed from, whatever was forced: a sheet kept in
    the folder it was packed from would be packed into itself."""
    if output.is_file() and any(output.samefile(path) for path in read):
        raise ValueError(
            f"the sheet would replace {output}, a picture it is packed from; pick another output"
        )


def write_sheet(
    input_dir: str | Path,
    output: str | Path,
    *,
    dry_run: bool = False,
    recursive: bool = False,
    sort: str = "natural",
    trim: bool = False,
    background: tuple[int, int, int, int] | None = None,
    atlas: str | Path | None = None,
    write_atlas: bool = True,
    on_progress: Callable[[int, int], None] | None = None,
    exports: list[str] | tuple[str, ...] = (),
    animation: str | None = None,
    fps: float = DEFAULT_FPS,
    loop: bool = True,
    animations: list[dict] | None = None,
    pixel_size: int | str | None = None,
    colors: int | None = None,
    keep_size: bool = False,
    frame_data: dict[str, dict] | None = None,
    anchors: bool = False,
    paths: list[str | Path] | None = None,
    **pack_kwargs,
) -> dict:
    """Pack ``input_dir`` into ``output`` and return the atlas.

    ``paths`` packs those images, in that order, instead of the ones found in ``input_dir``:
    frames from several folders on one sheet (``input_dir`` is then only what the atlas names).

    With ``dry_run`` the images are still read and placed, but no sheet is
    composited and nothing is written -- enough to report the sheet size and
    how much of it would be used.

    ``animations`` are the sheet's named animations (see
    :mod:`sprite_packer.animations`), kept in the atlas under ``animations``.

    ``exports`` names engines (see :mod:`sprite_packer.engines`) whose own
    description of the sheet is written beside it, carrying those animations;
    with none given, one called ``animation`` (default: the sheet's stem)
    playing every frame at ``fps``. The atlas lists the files under
    ``exports``; a dry run lists what it would have written.

    ``pixel_size`` (a block size, or ``"auto"``) and ``colors`` put the frames
    back on their own pixel grid and share a palette between them first (see
    :mod:`sprite_packer.pixelsnap`); the atlas records it under ``pixel_snap``.

    ``frame_data`` (frame name -> a dict) is carried into the atlas under each frame's ``data``.
    ``anchors`` fills it from ``input_dir``'s ``anchors.json`` instead (see
    :mod:`sprite_packer.anchors`): every frame gets a pivot, and its boxes and points when marked.
    """
    input_dir = Path(input_dir)
    output = Path(output)
    snapping = pixel_size is not None or bool(colors)
    _check_request(exports, fps, pixel_size is not None, anchors, frame_data, recursive)

    if paths is not None:
        images = [Path(path) for path in paths]
    else:
        images = find_images(input_dir, recursive=recursive, sort=sort)
    if not images:
        raise ValueError(f"no images found in {input_dir}")
    refuse_a_picture_read(output, images)

    sources = _load_sources(images, trim and not snapping, on_progress)
    snapped = None
    if snapping:
        sources, snapped = snap_sources(
            sources, pixel_size=pixel_size, colors=colors, keep_size=keep_size, trim=trim
        )

    if anchors:
        sizes = [(source.path.stem, source.source_size) for source in sources]
        marks = anchor_marks.load(input_dir, dict(sizes))
        frame_data = anchor_marks.frame_data(marks, sizes)

    layout = pack(sources, **pack_kwargs)

    settings = {
        "layout": layout.mode,
        "sort": sort,
        "trim": trim,
        "recursive": recursive,
        "padding": pack_kwargs.get("padding", 0),
        "margin": pack_kwargs.get("margin", 0),
        "max_width": pack_kwargs.get("max_width", DEFAULT_MAX_WIDTH),
        "pot": pack_kwargs.get("pot", False),
        "square": pack_kwargs.get("square", False),
        "background": list(background) if background else None,
        "dry_run": dry_run,
    }
    manifest = build_atlas(
        sources,
        layout,
        sheet_file=output.name,
        input_dir=input_dir,
        atlas_dir=(Path(atlas) if atlas else output).parent,
        settings=settings,
        frame_data=frame_data,
    )

    if snapped is not None:
        manifest["pixel_snap"] = snapped

    _set_animations(manifest, animations, exports, output, animation, fps, loop)

    if dry_run:
        return manifest

    output.parent.mkdir(parents=True, exist_ok=True)
    compose(sources, layout, background=background).save(output)
    if exports:
        write_exports(manifest, output, exports)

    if write_atlas:
        atlas_path = Path(atlas) if atlas else output.with_suffix(".json")
        atlas_path.parent.mkdir(parents=True, exist_ok=True)
        atlas_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")

    return manifest
