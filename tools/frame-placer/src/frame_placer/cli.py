"""Command line entry point."""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

from .earlier import others_in, refuse_other_manifest, said_others, said_taken_out
from .folder import ANCHORS_FILE, Manifest, place_folder, refuse_own_frames
from .images import SORTS
from .place import PlaceSettings, place_settings

PROGRESS_INTERVAL_S = 0.25

_EPILOG = """\
places
  The box has one size, --size, and each frame says where its top-left corner
  is: --at takes an X,Y per frame, in the frames' order. One X,Y alone is every
  frame's. Nothing is scaled.

  In a jump the character crosses a tall clip while the game moves the sprite
  itself, so the box goes up with her. To cut every frame to one box, or to a
  box found round the character, size-frames --crop does it too.

outside
  A box may reach past its frame; what lies there is see-through. One that
  shows nothing of its frame is refused. A place left of or above the frame
  starts with a minus, so join it with =: --at=-10,5.

examples
  place-frames cutouts/jump --size 544x575 --at 0,383 0,257 0,82 0,209 0,383
  place-frames cutouts/walk --size 675x675 --at 30,29
  place-frames cutouts/walk --size 140x140 --at=-6,-6
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="place-frames",
        description="Cut every frame to a box of one size, each frame at a place of its own.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    parser.add_argument("input", type=Path, help="folder of frames")
    parser.add_argument(
        "--size",
        required=True,
        metavar="WxH",
        help="the box's size, which every frame comes out at",
    )
    parser.add_argument(
        "--at",
        required=True,
        nargs="+",
        action="extend",
        metavar="X,Y",
        help="where the box's top-left corner is in each frame, in their order; one for all",
    )
    _add_shared_flags(parser)
    return parser


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o", "--output", type=Path, help="output folder (default: placed/<folder name>)"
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
        help="write into a non-empty folder, replacing the frames an earlier run left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def parse_size(value: str) -> list[int]:
    """``--size``: ``WxH``."""
    found = re.fullmatch(r"(\d+)x(\d+)", value.strip().lower())
    if found is None:
        raise UsageError(f"--size takes a size like 544x575, not {value!r}")
    return [int(found[1]), int(found[2])]


def parse_place(value: str) -> list[int]:
    """One ``--at``: ``X,Y``, either of them below 0 when it lies outside the frame."""
    found = re.fullmatch(r"(-?\d+),(-?\d+)", value.strip())
    if found is None:
        raise UsageError(f"--at takes places like 0,383, not {value!r}")
    return [int(found[1]), int(found[2])]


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
        output = args.output or Path("placed") / args.input.resolve().name
        refuse_own_frames(args.input, output)
        refuse_other_manifest(output)
        _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError and the settings' PlaceError are both one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gone: list[int] = []
    try:
        manifest = place_folder(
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
        _summarize(manifest, output, dry_run=args.dry_run, gone=sum(gone))
    return 0


def _prepare(args: argparse.Namespace) -> PlaceSettings:
    _require_directory(args.input, "folder")
    return place_settings(
        {"size": parse_size(args.size), "at": [parse_place(one) for one in args.at]}
    )


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


def _summarize(manifest: Manifest, output: Path, *, dry_run: bool, gone: int) -> None:
    info = manifest["place"]
    count = manifest["source"]["count"]
    places = {(x, y) for x, y in info["at"]}
    only = next(iter(places))
    where = f"at {only[0]},{only[1]}" if len(places) == 1 else f"at {len(places)} places"
    print(f"\r{count} frames cut to {'x'.join(map(str, info['size']))} {where}", file=sys.stderr)
    if info["outside"]:
        print(
            f"note: {info['outside']} box(es) reach past their frame; what lies there is see-through",
            file=sys.stderr,
        )
    if manifest["anchors_left"]:
        print(
            f"note: {ANCHORS_FILE} was left behind: the frames moved, so its marks would not fit",
            file=sys.stderr,
        )
    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    print("dry run: nothing written" if dry_run else f"written to {output}", file=sys.stderr)
    if not dry_run:
        others = others_in(output, [output / file["file"] for file in manifest["files"]])
        if others:
            print(said_others(others, output), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
