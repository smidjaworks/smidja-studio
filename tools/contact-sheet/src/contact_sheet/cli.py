"""Command line entry point."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from .images import SORTS, find_images
from .lineup import LAYOUTS, LINE_UP_CAPTIONS, read_stands, write_line_up
from .sheet import (
    CAPTIONS,
    DEFAULT_COLUMNS,
    DEFAULT_TILE,
    MAX_COLUMNS,
    TILE_RANGE,
    refuse_a_picture_read,
    write_contact_sheet,
)

PROGRESS_INTERVAL_S = 0.25

_EPILOG = f"""\
captions
  auto (default)  the prompt and seed when a manifest says them, else the file name
  prompt          the prompt, wrapped to the tile in up to three lines, and the seed
  seed            the seed alone
  name            the file name
  none            the images alone

  Prompts and seeds come from a manifest beside the images: the manifest.json
  asset-workbench's export writes, or a frame set's frameset.json. --manifest
  points at one somewhere else.

layout
  Each image is scaled to fit a square tile (--tile, {TILE_RANGE[0]}-{TILE_RANGE[1]} px) on a light ground,
  transparency showing as the ground, in rows of --columns (at most {MAX_COLUMNS}).

  --layout one-scale stands cut-out figures on a line instead, all at one
  scale, to see who is taller. The first (or the one --against names) is drawn
  --tile pixels tall, and its height runs as a dashed line through every row.
  The others are as large beside it as they were drawn, unless --heights says
  how tall they are. It is a JSON file, by the pictures' names:
    {{"emperor": {{"head": 103, "tall": 125}}, "bather": {{"soles": 120}}}}
  head and soles are rows of the picture, counted from its top: where the
  figure ends when a crown or a blade reaches further (left out, the highest
  and the lowest row anything shows in). tall is a percentage of the first
  one's height.

examples
  contact-sheet renders/run-20261012-162200
  contact-sheet exported -c 6 --tile 192 --caption seed
  contact-sheet frames/deer-walk --dry-run
  contact-sheet cutouts/people --layout one-scale --against sora --heights heights.json
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="contact-sheet",
        description="Lay a folder of images out on one page, each with its prompt and seed underneath.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    parser.add_argument("input", type=Path, help="folder of images")
    parser.add_argument(
        "-o", "--output", type=Path, help="output sheet (default: sheets/<folder>-contact.png)"
    )
    parser.add_argument(
        "-c",
        "--columns",
        type=int,
        default=DEFAULT_COLUMNS,
        help=f"images per row (default: {DEFAULT_COLUMNS})",
    )
    parser.add_argument(
        "--tile",
        type=int,
        default=DEFAULT_TILE,
        help=f"tile size in pixels (default: {DEFAULT_TILE})",
    )
    parser.add_argument(
        "--layout",
        choices=LAYOUTS,
        default="grid",
        help="grid (the default), or one-scale: figures on a line, one scale for all",
    )
    parser.add_argument(
        "--against",
        metavar="NAME",
        help="one-scale: the picture the others are measured against (default: the first)",
    )
    parser.add_argument(
        "--heights",
        type=Path,
        metavar="FILE",
        help="one-scale: a JSON file saying where figures end and how tall they are",
    )
    parser.add_argument(
        "--caption",
        choices=CAPTIONS,
        default="auto",
        help="what to write under each image (default: auto)",
    )
    parser.add_argument(
        "--manifest", type=Path, help="where the prompts and seeds are, if not beside the images"
    )
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="image order: natural (img_9 before img_10), name, mtime, none",
    )
    parser.add_argument(
        "--recursive", action="store_true", help="also lay out images in subfolders"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report the sheet it would make without writing anything",
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing sheet")
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )
    return parser


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None
    last = 0.0

    def report(drawn: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and drawn < total:
            return
        last = now
        print(f"\r  drawn {drawn}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        _validate(args)
        output = args.output or Path("sheets") / f"{args.input.resolve().name}-contact.png"
        if args.heights and output.with_suffix(".json").resolve() == args.heights.resolve():
            raise UsageError(
                f"{args.heights} says the heights, and the sheet's own json would replace it; "
                "pick another output"
            )
        refuse_a_picture_read(output, find_images(args.input, recursive=args.recursive))
        for written in (output, output.with_suffix(".json")):
            _refuse_existing(written, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        manifest = _line_up(args, output) if _is_line_up(args) else _grid(args, output)
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run, asked=args.caption)
    return 0


def _is_line_up(args: argparse.Namespace) -> bool:
    return args.layout == "one-scale"


def _grid(args: argparse.Namespace, output: Path) -> dict[str, object]:
    return write_contact_sheet(
        args.input,
        output,
        columns=args.columns,
        tile=args.tile,
        caption=args.caption,
        manifest=args.manifest,
        recursive=args.recursive,
        sort=args.sort,
        dry_run=args.dry_run,
        on_progress=_make_progress(args.quiet),
    )


def _line_up(args: argparse.Namespace, output: Path) -> dict[str, object]:
    return write_line_up(
        args.input,
        output,
        against=args.against,
        stands=read_stands(args.heights) if args.heights else None,
        columns=args.columns,
        height=args.tile,
        caption=args.caption,
        recursive=args.recursive,
        sort=args.sort,
        dry_run=args.dry_run,
        on_progress=_make_progress(args.quiet),
    )


def _validate(args: argparse.Namespace) -> None:
    if not args.input.is_dir():
        raise UsageError(f"no such folder: {args.input}")
    if args.manifest is not None and not args.manifest.is_file():
        raise UsageError(f"no such manifest: {args.manifest}")
    if not 1 <= args.columns <= MAX_COLUMNS:
        raise UsageError(f"--columns must be 1 to {MAX_COLUMNS}")
    if not TILE_RANGE[0] <= args.tile <= TILE_RANGE[1]:
        raise UsageError(f"--tile must be {TILE_RANGE[0]} to {TILE_RANGE[1]}")
    if not _is_line_up(args):
        if args.against is not None or args.heights is not None:
            raise UsageError("--against and --heights are for --layout one-scale")
        return
    if args.heights is not None and not args.heights.is_file():
        raise UsageError(f"no such file: {args.heights}")
    if args.manifest is not None or args.caption not in LINE_UP_CAPTIONS:
        raise UsageError("--layout one-scale writes names under the figures, not prompts or seeds")


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _summarize(manifest: dict, output: Path, *, dry_run: bool, asked: str) -> None:
    sheet, settings = manifest["sheet"], manifest["settings"]
    across = min(settings["columns"], manifest["count"])
    rows = -(-manifest["count"] // across)
    laid = f"{across} across, {rows} down, captioned by {settings['caption']}"
    if "against" in settings:
        laid = f"{across} across, {rows} down, at one scale beside {settings['against']}"
    print(
        f"\r{manifest['count']} images on a {sheet['width']}x{sheet['height']} sheet ({laid})",
        file=sys.stderr,
    )
    if isinstance(settings["captions_from"], list):
        print(
            f"captions from {len(settings['captions_from'])} manifests, one per folder",
            file=sys.stderr,
        )
    elif settings["captions_from"]:
        # The sheet's json says it from the sheet's folder; say it from where the command ran.
        seen = Path(os.path.normpath(output.parent / settings["captions_from"]))
        print(f"captions from {seen}", file=sys.stderr)
    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        print(f"written to {output} and {output.with_suffix('.json')}", file=sys.stderr)

    if manifest["skipped"]:
        names = ", ".join(manifest["skipped"][:3]) + (
            " ..." if len(manifest["skipped"]) > 3 else ""
        )
        print(
            f"\nnote: {len(manifest['skipped'])} could not be read as images and were left out: {names}",
            file=sys.stderr,
        )
    if asked == "auto" and "against" not in settings and not settings["captions_from"]:
        print(
            "\nnote: there is no manifest beside the images, so each is captioned with its file\n"
            "      name. If the prompts and seeds are written down elsewhere, point at them:\n"
            "        contact-sheet <folder> --manifest path/to/manifest.json",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
