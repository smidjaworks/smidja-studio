"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .earlier import others_in, refuse_other_manifest, said_others, said_taken_out
from .extract import write_frames

PROGRESS_INTERVAL_S = 0.25


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract-frames",
        description="Extract the frames of a video as PNGs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples
  extract-frames capture.mp4
  extract-frames capture.mp4 --dry-run
  extract-frames capture.mp4 --start 12 --end 18
  extract-frames capture.mp4 --max-frames 50 -o sprites/run
""",
    )
    parser.add_argument("input", type=Path, help="path to the video file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output directory (default: frames/<video name>/)",
    )
    parser.add_argument("--start", type=float, help="skip to this time, in seconds")
    parser.add_argument("--end", type=float, help="stop at this time, in seconds")
    parser.add_argument("--max-frames", type=int, help="stop after extracting this many frames")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report how many frames are in range without writing anything",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into the output directory even if it is not empty, "
        "replacing the frames an earlier run left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )
    return parser


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None

    last = 0.0

    def report(decoded: int, kept: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S:
            return
        last = now
        print(f"\r  decoded {decoded}, kept {kept}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if not args.input.is_file():
        print(f"error: no such file: {args.input}", file=sys.stderr)
        return 2
    if args.start is not None and args.end is not None and args.end <= args.start:
        print("error: --end must be greater than --start", file=sys.stderr)
        return 2
    if args.max_frames is not None and args.max_frames < 1:
        print("error: --max-frames must be 1 or more", file=sys.stderr)
        return 2

    output = args.output or Path("frames") / args.input.stem
    try:
        refuse_other_manifest(output)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not args.dry_run and not args.force and output.is_dir() and any(output.iterdir()):
        print(
            f"error: {output} is not empty; pass --force to replace what the last run left there",
            file=sys.stderr,
        )
        return 2

    gone: list[int] = []
    try:
        manifest = write_frames(
            args.input,
            output,
            dry_run=args.dry_run,
            replace=args.force,
            on_replaced=gone.append,
            start=args.start,
            end=args.end,
            max_frames=args.max_frames,
            on_progress=_make_progress(args.quiet),
        )
    except Exception as exc:  # noqa: BLE001 - surface any decode failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run, gone=sum(gone))
    return 0


def _summarize(manifest: dict, output: Path, *, dry_run: bool, gone: int) -> None:
    extracted = manifest["frames_extracted"]
    decoded = manifest["frames_decoded"]
    of_total = f" of {decoded} decoded" if decoded else ""
    print(f"\r{extracted}{of_total} frames", file=sys.stderr)

    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
        return
    print(f"written to {output}", file=sys.stderr)
    others = others_in(output, [output / frame["file"] for frame in manifest["frames"]])
    if others:
        print(said_others(others, output), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
