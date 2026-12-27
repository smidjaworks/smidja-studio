"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable
from pathlib import Path

from .earlier import (
    others_in,
    refuse_other_manifest,
    refuse_source,
    said_others,
    said_taken_out,
)
from .folder import ANCHORS_FILE, Manifest, sequence_folder
from .images import SORTS, find_images
from .sequence import parse_sequence

PROGRESS_INTERVAL_S = 0.25
# The most frame numbers the summary says out; the manifest has them all.
SAID = 24

_EPILOG = """\
frames
  --frames names them by number, counted from 0 in the folder's order, and the
  order you write is the order they play in: 8,10,13,10 shows frame 10 twice.
  7-51/2 is every second frame from 7 to 51, 12-23 is all of them, and 23-12
  plays them backwards. Parts follow one another: 0-10/2,10,10,8-0/2.

or pick-frames
  sequence-frames is for frames you know: it takes exactly those, every time.
  To find the good frames of a new clip, let pick-frames suggest them. It keeps
  them in the clip's order and never takes one twice.

names
  Each copy starts with its place, as 003_frame_000010_t0.417s.png, so the next
  tool, which sorts by name, plays them in this order.

examples
  sequence-frames frames/walk --frames 7-51/2
  sequence-frames frames/down --frames 8,10,13,10 -o sequenced/hurt
  sequence-frames frames/fall --frames 46-6/4 -o sequenced/getting-up
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sequence-frames",
        description="Copy frames of a folder by number, in the order they play.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    parser.add_argument("input", type=Path, help="folder of frames")
    parser.add_argument(
        "--frames",
        required=True,
        metavar="ORDER",
        help="the frames in the order they play, counted from 0: 8,10,13,10 or 7-51/2",
    )
    _add_shared_flags(parser)
    return parser


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o", "--output", type=Path, help="output folder (default: sequenced/<folder name>)"
    )
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="what the numbers count: natural (frame_9 before frame_10), name, mtime, none",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="report what would be copied without writing"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into a non-empty folder, replacing the frames an earlier run left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def _make_progress(quiet: bool) -> Callable[[int, int], None] | None:
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None

    last = 0.0

    def report(copied: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and copied < total:
            return
        last = now
        print(f"\r  copied {copied}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _require_directory(args.input, "folder")
        order = parse_sequence(args.frames)
        output = args.output or Path("sequenced") / args.input.resolve().name
        refuse_source(args.input, output, find_images(args.input))
        refuse_other_manifest(output)
        _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError and the order's SequenceError are both one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gone: list[int] = []
    try:
        manifest = sequence_folder(
            args.input,
            output,
            order,
            sort=args.sort,
            dry_run=args.dry_run,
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


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


def _summarize(manifest: Manifest, output: Path, *, dry_run: bool, gone: int) -> None:
    order = manifest["order"]
    said = ", ".join(map(str, order[:SAID])) + (", ..." if len(order) > SAID else "")
    different = len(set(order))
    twice = "" if different == len(order) else f", {different} different ones"
    print(
        f"\r{len(order)} frames of {manifest['source']['frames_found']}{twice}: {said}",
        file=sys.stderr,
    )
    if manifest["anchors_left"]:
        print(
            f"note: {ANCHORS_FILE} was left behind: it is kept by the frames' names, and they "
            "have new ones",
            file=sys.stderr,
        )
    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    print("dry run: nothing written" if dry_run else f"written to {output}", file=sys.stderr)
    if not dry_run:
        others = others_in(output, [output / frame["file"] for frame in manifest["frames"]])
        if others:
            print(said_others(others, output), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
