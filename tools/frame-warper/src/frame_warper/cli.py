"""Command line entry point."""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

from .earlier import others_in, refuse_other_manifest, said_others, said_taken_out
from .folder import ANCHORS_FILE, Manifest, refuse_own_frames, warp_folder
from .images import SORTS
from .warp import RESAMPLES, WALLS, WarpSettings, warp_settings

PROGRESS_INTERVAL_S = 0.25

_EPILOG = """\
where it goes
  Say one: --floor, --wall, --corners or --to.

  --floor 3x2 lays a drawing made from straight above on the floor of an
  isometric room, over 3 tiles along the right wall and 2 along the left one.
  Its top left corner lies in the room's far corner. --wall hangs a drawing
  made from straight in front on the left or the right wall, --wide tiles
  along it; its height follows from the drawing's shape. Both need --tile, the
  size of one tile of the floor on the screen. The middle of the picture made
  is the middle of those tiles.

  --corners says where the four corners go. The picture made is the box round
  them.

the way back
  --from names four corners in the picture itself, and only what lies between
  them is taken. With --to it comes out straight, at that size: a carpet out
  of a drawn room.

corners
  Four X,Y each, clockwise from the top left: top left, top right, bottom
  right, bottom left. One that starts with a minus is joined with =, and the
  flag is said again for the next: --corners=-5,10 --corners 80,0 90,60 0,70.

pixels
  They are copied as they are, so pixel art stays that and gets no new
  colours. --resample smooth is for painted art. Give it the drawing at its
  full size: one shrunk before loses twice.

examples
  warp-frames art/rug --floor 3x3 --tile 120x60
  warp-frames art/sign --wall left --wide 1.5 --tile 120x60
  warp-frames art/sign --corners 0,20 90,0 90,60 0,88
  warp-frames art/inn --from 480,196 750,330 480,466 210,330 --to 512x512
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="warp-frames",
        description=(
            "Lay flat pictures on the floor or a wall of an isometric room, or pull their four "
            "corners anywhere."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    parser.add_argument("input", type=Path, help="folder of pictures")
    _add_place_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_place_arguments(parser: argparse.ArgumentParser) -> None:
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument(
        "--floor", metavar="WxD", help="lie on the floor: tiles along the right wall, the left one"
    )
    where.add_argument("--wall", choices=WALLS, help="hang on that wall, --wide tiles along it")
    where.add_argument(
        "--corners",
        nargs="+",
        action="extend",
        metavar="X,Y",
        help="where the four corners go, clockwise from the top left",
    )
    where.add_argument("--to", metavar="WxH", help="with --from: make it flat, at this size")
    parser.add_argument(
        "--tile", metavar="WxH", help="one tile of the floor on the screen, like 120x60"
    )
    parser.add_argument("--wide", type=float, metavar="TILES", help="with --wall: how wide it is")
    parser.add_argument(
        "--high",
        type=float,
        metavar="PX",
        help="with --wall: its height (default: from the drawing's shape)",
    )
    parser.add_argument(
        "--from",
        dest="source",
        nargs="+",
        action="extend",
        metavar="X,Y",
        help="take only what lies between these four corners of the picture",
    )
    parser.add_argument(
        "--resample",
        choices=RESAMPLES,
        default="nearest",
        help="nearest copies pixels as they are (pixel art), smooth blends them",
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o", "--output", type=Path, help="output folder (default: warped/<folder name>)"
    )
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order: natural (frame_9 before frame_10), name, mtime, none",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="report what would change without writing"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into a non-empty folder, replacing the pictures an earlier run left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def parse_size(value: str, flag: str) -> list[float]:
    """A ``WxH``; tiles may be parts of one (``1.5x2``)."""
    found = re.fullmatch(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", value.strip().lower())
    if found is None:
        raise UsageError(f"{flag} takes a size like 120x60, not {value!r}")
    return [float(found[1]), float(found[2])]


def parse_corners(values: list[str], flag: str) -> list[list[float]]:
    """Four ``X,Y``, either of them below 0 when it lies outside."""
    corners: list[list[float]] = []
    for value in values:
        found = re.fullmatch(r"(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", value.strip())
        if found is None:
            raise UsageError(f"{flag} takes corners like 0,20, not {value!r}")
        corners.append([float(found[1]), float(found[2])])
    if len(corners) != 4:
        raise UsageError(f"{flag} takes four corners, not {len(corners)}")
    return corners


def _make_progress(quiet: bool) -> Callable[[int, int], None] | None:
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
        print(f"\r  read {loaded}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        settings = _prepare(args)
        output = args.output or Path("warped") / args.input.resolve().name
        refuse_own_frames(args.input, output)
        refuse_other_manifest(output)
        _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError and the settings' WarpError are both one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gone: list[int] = []
    try:
        manifest = warp_folder(
            args.input,
            output,
            settings,
            sort=args.sort,
            dry_run=args.dry_run,
            replace=args.force,
            on_replaced=gone.append,
            on_progress=_make_progress(args.quiet),
        )
    except ValueError as exc:
        print(f"\rerror: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(args, manifest, output, gone=sum(gone))
    return 0


def _prepare(args: argparse.Namespace) -> WarpSettings:
    _require_directory(args.input, "folder")
    knobs: dict[str, object] = {
        "wall": args.wall,
        "wide": args.wide,
        "high": args.high,
        "resample": args.resample,
    }
    for name in ("floor", "tile", "to"):
        if getattr(args, name) is not None:
            knobs[name] = parse_size(getattr(args, name), f"--{name}")
    if args.corners is not None:
        knobs["corners"] = parse_corners(args.corners, "--corners")
    if args.source is not None:
        knobs["from"] = parse_corners(args.source, "--from")
    return warp_settings(knobs)


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


def _said(args: argparse.Namespace, at: list[int]) -> str:
    """What was done, in the words it was asked in."""
    if args.floor:
        return f"laid on the floor over {args.floor} tiles"
    if args.wall:
        return f"hung on the {args.wall} wall, {args.wide:g} tiles wide"
    if args.corners:
        return f"pulled to four corners, from {at[0]},{at[1]} on"
    return "made flat"


def _summarize(args: argparse.Namespace, manifest: Manifest, output: Path, *, gone: int) -> None:
    count = manifest["source"]["count"]
    sizes = {(width, height) for width, height in (file["to"] for file in manifest["files"])}
    width, height = next(iter(sizes))
    size = f"{width}x{height}" if len(sizes) == 1 else f"{len(sizes)} sizes"
    frames = "1 picture" if count == 1 else f"{count} pictures"
    print(f"\r{frames} {_said(args, manifest['warp']['at'])}: {size}", file=sys.stderr)
    if manifest["anchors_left"]:
        print(
            f"note: {ANCHORS_FILE} was left behind: the pixels moved, so its marks would not fit",
            file=sys.stderr,
        )
    if gone:
        print(said_taken_out(gone, output, dry_run=args.dry_run), file=sys.stderr)
    print("dry run: nothing written" if args.dry_run else f"written to {output}", file=sys.stderr)
    if not args.dry_run:
        others = others_in(output, [output / file["file"] for file in manifest["files"]])
        if others:
            print(said_others(others, output), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
