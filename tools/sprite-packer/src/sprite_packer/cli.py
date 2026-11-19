"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from PIL import ImageColor

from .anchors import FILE as ANCHORS_FILE
from .engines import DEFAULT_FPS, ENGINES, export_path
from .images import SORTS
from .layout import DEFAULT_MAX_WIDTH
from .sheet import write_sheet

PROGRESS_INTERVAL_S = 0.25

# A grid of mismatched sizes pads every frame out to the largest one, which can
# leave most of the sheet empty. Say so rather than let the user ship it.
LOW_OCCUPANCY = 0.6
LOW_OCCUPANCY_MIN_SPRITES = 4

_EPILOG = """\
layout
  grid (default)  uniform cells, filled left to right, top to bottom. The cell
                  is the largest source image unless --cell says otherwise, and
                  smaller frames are centred in it. Predictable: an engine can
                  slice the sheet by columns x rows without reading the atlas.
  packed          sprites sorted tall-to-short onto shelves, wrapping at
                  --max-width. Much tighter when the images differ in size, but
                  only navigable through the atlas.

trimming
  --trim crops transparent borders before packing. In grid mode the frames stay
  registered -- each one is placed back at the offset it was cropped from, so
  the animation does not jitter -- and the atlas records the original size.

pixel snap
  An image model's "pixel art" is painted in soft blocks of N screen pixels.
  --pixel-snap finds N from where the colour changes and takes one colour per
  block, giving each frame at its true size (--pixel-snap 8 skips the guess).
  --colors N then gives every frame one shared palette of at most N colours,
  so they do not flicker between frames; it works without --pixel-snap too.
  --keep-size scales the clean pixels back up to about the old size.

anchors
  A folder that holds anchors.json (a pivot, hurtbox, hitbox and named points
  per frame, as asset-workbench's edit stage writes them) has them carried into
  the atlas under each frame's "data"; every frame gets a pivot, the first
  marked frame filling in for the unmarked ones. --no-anchors leaves them out.
  Pixel snap resizes the frames the marks sit on, so it leaves them out too.

engine exports
  --export godot|aseprite|unity (repeat it for several) also writes what that
  engine loads directly, beside the sheet: a Godot 4 SpriteFrames (.tres),
  Aseprite's JSON (.aseprite.json) or Unity's importer settings (.png.meta).
  Each describes one animation, named by --animation (default: the sheet's
  name) and played at --fps; --no-loop plays it once.

animations
  --animations FILE gives the sheet any number of named animations instead:
  a JSON list of {"name", "frames", "durations", "loop"}, where frames are
  indices into the sheet (in packing order, repeats allowed), durations are
  milliseconds per played frame and loop counts plays (0: forever). They are
  kept in the atlas under "animations" and every export carries them all.

examples
  pack-sprites frames/run
  pack-sprites frames/run --export godot --fps 10
  pack-sprites frames/fox --export godot --animations fox-animations.json
  pack-sprites cutouts/run --pixel-snap --colors 16
  pack-sprites cutouts/hero --no-anchors
  pack-sprites frames/run -c 8 --padding 2
  pack-sprites frames/run --dry-run --trim
  pack-sprites icons --layout packed --trim --pot -o out/icons.png
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pack-sprites",
        description="Pack a folder of images into a sprite sheet and an atlas.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_layout_arguments(parser)
    _add_reading_arguments(parser)
    _add_atlas_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="folder of images to pack")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output sheet (default: sheets/<folder name>.png)",
    )


def _add_layout_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--layout",
        dest="mode",
        choices=("grid", "packed"),
        default="grid",
        help="uniform grid, or shelf-packed by size",
    )
    parser.add_argument("-c", "--columns", type=int, help="grid columns")
    parser.add_argument("-r", "--rows", type=int, help="grid rows")
    parser.add_argument(
        "--cell", help="force the grid cell size, as WxH (default: the largest image)"
    )
    parser.add_argument(
        "-p",
        "--padding",
        type=int,
        default=0,
        help="pixels of gap between sprites (default: 0)",
    )
    parser.add_argument(
        "-m",
        "--margin",
        type=int,
        default=0,
        help="pixels of border around the sheet (default: 0)",
    )
    parser.add_argument(
        "--trim", action="store_true", help="crop transparent borders before packing"
    )
    parser.add_argument(
        "--max-width",
        type=int,
        default=DEFAULT_MAX_WIDTH,
        help=f"packed layout wraps at this width (default: {DEFAULT_MAX_WIDTH})",
    )
    parser.add_argument(
        "--pot",
        action="store_true",
        help="round the sheet up to a power of two",
    )
    parser.add_argument("--square", action="store_true", help="make the sheet square")
    parser.add_argument(
        "--pixel-snap",
        nargs="?",
        const="auto",
        metavar="N",
        help="put pixel art back on its own grid: N-pixel blocks, or found when N is left out",
    )
    parser.add_argument(
        "--colors", type=int, help="share one palette of at most N colours between the frames"
    )
    parser.add_argument(
        "--keep-size",
        action="store_true",
        help="scale snapped frames back up to about their old size",
    )
    parser.add_argument(
        "--background",
        default="none",
        help="fill colour: none (default), #rrggbb[aa], a colour name, or r,g,b[,a]",
    )


def _add_reading_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order: natural (frame_9 before frame_10), name, mtime, none",
    )
    parser.add_argument("--recursive", action="store_true", help="also pack images in subfolders")


def _add_atlas_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--atlas", type=Path, help="atlas path (default: the sheet path, as .json)")
    parser.add_argument(
        "--no-atlas",
        dest="write_atlas",
        action="store_false",
        help="write the sheet only",
    )
    parser.add_argument(
        "--no-anchors",
        dest="anchors",
        action="store_false",
        help="leave the folder's anchors.json out of the atlas",
    )
    parser.add_argument(
        "--export",
        dest="exports",
        action="append",
        choices=ENGINES,
        default=[],
        help="also write this engine's file beside the sheet; repeat for several",
    )
    parser.add_argument(
        "--animation", help="the exported animation's name (default: the sheet's name)"
    )
    parser.add_argument(
        "--fps",
        type=float,
        default=DEFAULT_FPS,
        help=f"the exported animation's frame rate (default: {DEFAULT_FPS:g})",
    )
    parser.add_argument(
        "--no-loop",
        dest="loop",
        action="store_false",
        help="the exported animation plays once instead of looping",
    )
    parser.add_argument(
        "--animations",
        type=Path,
        metavar="FILE",
        help="a JSON list of the sheet's named animations, kept in the atlas and "
        "written into every export (instead of --animation/--fps/--no-loop)",
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report the sheet it would produce without writing anything",
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing sheet")
    parser.add_argument("-q", "--quiet", action="store_true", help="suppress progress output")


_CELL = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)


def parse_cell(value: str) -> tuple[int, int]:
    match = _CELL.match(value.strip())
    if not match:
        raise ValueError(f"cell must look like 64x64, not {value!r}")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise ValueError("cell must be at least 1x1")
    return width, height


def parse_color(value: str) -> tuple[int, int, int, int] | None:
    """Parse a background colour, or None for transparent."""
    value = value.strip()
    if value.lower() in ("none", "transparent"):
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


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None

    last = 0.0

    def report(loaded: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and loaded < total:
            return
        last = now
        print(f"\r  loaded {loaded}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _validate(args)
        cell = parse_cell(args.cell) if args.cell else None
        background = parse_color(args.background)
        animations = _read_animations(args.animations)
        output = args.output or Path("sheets") / f"{args.input.resolve().name}.png"
        _refuse_existing(output, dry_run=args.dry_run, force=args.force)
        for engine in args.exports:
            _refuse_existing(export_path(output, engine), dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    anchors = _carry_anchors(args)
    try:
        atlas = write_sheet(
            args.input,
            output,
            anchors=anchors,
            dry_run=args.dry_run,
            recursive=args.recursive,
            sort=args.sort,
            trim=args.trim,
            background=background,
            atlas=args.atlas,
            write_atlas=args.write_atlas,
            on_progress=_make_progress(args.quiet),
            exports=args.exports,
            animation=args.animation,
            fps=args.fps,
            loop=args.loop,
            animations=animations,
            pixel_size=args.pixel_snap,
            colors=args.colors,
            keep_size=args.keep_size,
            mode=args.mode,
            columns=args.columns,
            rows=args.rows,
            cell=cell,
            padding=args.padding,
            margin=args.margin,
            max_width=args.max_width,
            pot=args.pot,
            square=args.square,
        )
    except Exception as exc:  # noqa: BLE001 - surface any pack failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        atlas_path = None
        if args.write_atlas:
            atlas_path = args.atlas or output.with_suffix(".json")
        _summarize(
            atlas,
            output,
            atlas_path=atlas_path,
            trim=args.trim,
            dry_run=args.dry_run,
        )
    return 0


def _validate(args: argparse.Namespace) -> None:
    _require_directory(args.input, "folder")
    for name in ("padding", "margin"):
        if getattr(args, name) < 0:
            raise UsageError(f"--{name} must be >= 0")
    if not args.fps > 0:
        raise UsageError("--fps must be above 0")
    snap = args.pixel_snap
    if snap not in (None, "auto") and (not snap.isdigit() or int(snap) < 1):
        raise UsageError(f"--pixel-snap takes a block size of 1 or more, not {snap!r}")
    if args.colors is not None and not 1 <= args.colors <= 256:
        raise UsageError("--colors must be between 1 and 256")
    if args.keep_size and args.pixel_snap is None:
        raise UsageError("--keep-size only means something with --pixel-snap")
    if args.animations is not None and args.animation is not None:
        raise UsageError(
            "--animation names a whole-sheet animation; --animations already names them"
        )
    if args.animations is not None and not args.animations.is_file():
        raise UsageError(f"no such file: {args.animations}")


def _carry_anchors(args: argparse.Namespace) -> bool:
    """Whether the folder's anchors.json goes into the atlas; a note when pixel snap stops it."""
    if not args.anchors or not (args.input / ANCHORS_FILE).is_file():
        return False
    if args.pixel_snap is None and not args.colors:
        return True
    if not args.quiet:
        print(
            f"note: {ANCHORS_FILE} left out: pixel snap resizes the frames it marks\n"
            "      (--no-anchors leaves it out without this note)",
            file=sys.stderr,
        )
    return False


def _read_animations(path: Path | None) -> list[dict] | None:
    if path is None:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise UsageError(f"{path} is not JSON: {exc}") from None


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _summarize(
    atlas: dict,
    output: Path,
    *,
    atlas_path: Path | None,
    trim: bool,
    dry_run: bool,
) -> None:
    sheet = atlas["sheet"]
    count = atlas["source"]["count"]
    used = f"{atlas['occupancy'] * 100:.0f}% used"

    if sheet["layout"] == "grid":
        cell = sheet["cell"]
        shape = (
            f"grid, {sheet['columns']}x{sheet['rows']} of {cell['width']}x{cell['height']} cells"
        )
    else:
        shape = "packed"

    print(
        f"\r{count} sprites packed into {sheet['width']}x{sheet['height']} ({shape}, {used})",
        file=sys.stderr,
    )

    snapped = atlas.get("pixel_snap")
    if snapped:
        print(_snap_line(snapped), file=sys.stderr)
        if snapped["detected"] and snapped["size"] <= 1:
            print(
                "note: no grid showed in these frames. If they are pixel art, give the\n"
                "      block size the model painted at:\n"
                "        pack-sprites <folder> --pixel-snap 8",
                file=sys.stderr,
            )

    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        also = f" and {atlas_path}" if atlas_path else ""
        print(f"written to {output}{also}", file=sys.stderr)
    for export in atlas.get("exports", []):
        verb = "would write" if dry_run else "wrote"
        print(f"{export['engine']}: {verb} {output.with_name(export['file'])}", file=sys.stderr)
    if any("data" in frame for frame in atlas["frames"]):
        print(f"anchors: carried from {ANCHORS_FILE}, a pivot on every frame", file=sys.stderr)
    if atlas.get("animations"):
        listed = ", ".join(f"{a['name']} ({len(a['frames'])})" for a in atlas["animations"])
        print(f"animations: {listed}", file=sys.stderr)

    if _wasteful(atlas):
        advice = (
            "        pack-sprites <folder> --layout packed"
            if trim
            else "        pack-sprites <folder> --trim --layout packed"
        )
        print(
            "\nnote: most of this sheet is empty. A grid is sized by its cells, and\n"
            "      every frame claims a whole one whether it fills it or not.\n"
            "      Packing by size instead would use the space:\n" + advice,
            file=sys.stderr,
        )


def _snap_line(snapped: dict) -> str:
    before = "x".join(map(str, snapped["from"]))
    after = "x".join(map(str, snapped["to"]))
    colours = f", {len(snapped['palette'])} colours shared" if snapped["colors"] else ""
    if snapped["size"] <= 1:
        how = "no pixel grid found" if snapped["detected"] else "a block size of 1"
        return f"pixel snap: {how}, frames left at {before}{colours}"
    how = "found" if snapped["detected"] else "given"
    return f"pixel snap: {snapped['size']}px blocks ({how}), {before} frames now {after}{colours}"


def _wasteful(atlas: dict) -> bool:
    """Did the grid leave most of the sheet unclaimed by any frame?

    Only grids can waste space this way -- a shelf pack is already as tight as
    this packer gets, so there would be nothing to suggest.
    """
    return (
        atlas["sheet"]["layout"] == "grid"
        and atlas["source"]["count"] >= LOW_OCCUPANCY_MIN_SPRITES
        and atlas["occupancy"] < LOW_OCCUPANCY
    )


if __name__ == "__main__":
    raise SystemExit(main())
