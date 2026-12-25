"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .depth import DEPTH_NOTES, DEPTHS
from .images import SORTS
from .palette import (
    ACCENTS,
    DEFAULT_ALPHA_THRESHOLD,
    DEFAULT_COLORS,
    DEFAULT_DEPTH,
    DEFAULT_METHOD,
    MAX_COLORS,
    ORDERS,
    write_palette,
)
from .quantize import METHODS
from .roles import ROLES

PROGRESS_INTERVAL_S = 0.25

# Colours the summary prints on one line.
SUMMARY_COLUMNS = 6

_DEPTH_LINES = "\n".join(f"  {bits:<3} {DEPTHS[bits].name}  {DEPTH_NOTES[bits]}" for bits in DEPTHS)

_EPILOG = f"""\
depth
{_DEPTH_LINES}

  Pixels are snapped to the depth before the palette is chosen, and the palette
  after, so every colour written is one that depth can show. The JSON gives each
  colour's 8-bit rgb and hex, and its levels and packed value at the depth.

methods
  median-cut  splits the colours into boxes by their widest channel (default)
  octree      Pillow's fast octree; quicker on big images, a little coarser
  kmeans      median cut, then moved to the weighted mean of its pixels; truest
  exact       every distinct colour as it is; refuses past --colors

accents
  fold        the colours that cover the images best; small bright ones melt
              into their neighbours (default)
  keep        read a wider palette (16, or three times --colors) and keep the
              --colors most important, so eyes or a gem stay a colour of their own

roles
  dominant    the one to three largest colours, together about half the pixels
  secondary   any other colour covering 5% or more
  accent      smaller, but saturated and far from every larger colour (eyes, a gem)
  detail      the rest: shading steps, outlines, edge blends

  Each colour also gets an importance, 0 to 1: mostly its share, partly how much
  it stands out. The summary lists the colours by role.

order
  count       most pixels first (default)
  importance  most important first
  luminance   dark to light
  hue         greys dark to light, then round the colour wheel from red

  A folder gives one palette shared by all its images, as a sprite's frames need.

examples
  extract-palette cutouts/fox-girl
  extract-palette hero.png -n 8 --depth 15 --order luminance --swatch
  extract-palette tiles/ --method exact -n 32 --dry-run
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract-palette",
        description="Read the colour palette out of an image or a folder of images, as JSON.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_palette_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="an image, or a folder of images")
    parser.add_argument(
        "-o", "--output", type=Path, help="palette file (default: palettes/<name>.json)"
    )


def _add_palette_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-n",
        "--colors",
        type=int,
        default=DEFAULT_COLORS,
        help=f"most colours in the palette, 1 to {MAX_COLORS} (default: {DEFAULT_COLORS})",
    )
    parser.add_argument(
        "-m",
        "--method",
        choices=METHODS,
        default=DEFAULT_METHOD,
        help=f"how the colours are chosen (default: {DEFAULT_METHOD})",
    )
    parser.add_argument(
        "-d",
        "--depth",
        type=int,
        choices=list(DEPTHS),
        default=DEFAULT_DEPTH,
        help=f"bits per colour (default: {DEFAULT_DEPTH})",
    )
    parser.add_argument(
        "--alpha-threshold",
        type=int,
        default=DEFAULT_ALPHA_THRESHOLD,
        help=f"skip pixels with less alpha than this, 0 counts all (default: {DEFAULT_ALPHA_THRESHOLD})",
    )
    parser.add_argument(
        "--accents",
        choices=ACCENTS,
        default="fold",
        help="fold small bright colours away or keep them (default: fold)",
    )
    parser.add_argument(
        "--order", choices=ORDERS, default="count", help="colour order (default: count)"
    )
    parser.add_argument(
        "--swatch", action="store_true", help="also write the palette as squares, a .png beside"
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="image order in a folder: natural (img_9 before img_10), name, mtime, none",
    )
    parser.add_argument("--recursive", action="store_true", help="also read images in subfolders")
    parser.add_argument(
        "--dry-run", action="store_true", help="print the palette without writing anything"
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing palette")
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None
    last = 0.0

    def report(read: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and read < total:
            return
        last = now
        print(f"\r  read {read}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        _validate(args)
        output = args.output or Path("palettes") / f"{_name(args.input)}.json"
        _refuse_existing(output, dry_run=args.dry_run, force=args.force)
        if args.swatch:
            swatch = output.with_suffix(".png")
            _refuse_existing(swatch, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        manifest = write_palette(
            args.input,
            output,
            colors=args.colors,
            method=args.method,
            depth=args.depth,
            alpha_threshold=args.alpha_threshold,
            order=args.order,
            accents=args.accents,
            swatch_png=args.swatch,
            recursive=args.recursive,
            sort=args.sort,
            dry_run=args.dry_run,
            on_progress=_make_progress(args.quiet),
        )
    except ValueError as exc:
        print(f"\rerror: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run)
        _advise(manifest)
    return 0


def _name(input: Path) -> str:
    """The palette's default name: the image's stem, or the folder's name."""
    return input.stem if input.is_file() else input.resolve().name


def _validate(args: argparse.Namespace) -> None:
    if not args.input.exists():
        raise UsageError(f"no such image or folder: {args.input}")
    if not 1 <= args.colors <= MAX_COLORS:
        raise UsageError(f"--colors must be 1 to {MAX_COLORS}")
    if not 0 <= args.alpha_threshold <= 255:
        raise UsageError("--alpha-threshold must be 0 to 255")
    if args.output is not None and args.output.suffix.lower() != ".json":
        raise UsageError(f"--output must end in .json: {args.output}")


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _summarize(manifest: dict, output: Path, *, dry_run: bool) -> None:
    settings, depth = manifest["settings"], manifest["depth"]
    images = len(manifest["images"])
    print(
        f"\r{manifest['count']} colours from {images} image{'s' * (images != 1)} "
        f"({manifest['pixels']} pixels, {manifest['distinct']} distinct at "
        f"{depth['bits']}-bit {depth['name']}, {settings['method']})",
        file=sys.stderr,
    )
    for role in ROLES:
        _print_role(role, [c for c in manifest["colors"] if c["role"] == role])
    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    elif manifest["swatch"]:
        print(f"written to {output} and {output.with_suffix('.png')}", file=sys.stderr)
    else:
        print(f"written to {output}", file=sys.stderr)


def _print_role(role: str, colours: list[dict]) -> None:
    """One role's colours in the palette's order, six to a line, under the role's name."""
    entries = [f"{c['hex']} {c['share'] * 100:5.1f}%" for c in colours]
    for start in range(0, len(entries), SUMMARY_COLUMNS):
        label = role if start == 0 else ""
        line = "   ".join(entries[start : start + SUMMARY_COLUMNS])
        print(f"  {label:<10}{line}", file=sys.stderr)


def _advise(manifest: dict) -> None:
    if manifest["skipped"]:
        names = ", ".join(manifest["skipped"][:3]) + (
            " ..." if len(manifest["skipped"]) > 3 else ""
        )
        print(
            f"\nnote: {len(manifest['skipped'])} could not be read as images and were left out: {names}",
            file=sys.stderr,
        )
    asked, bits = manifest["settings"]["colors"], manifest["depth"]["bits"]
    if manifest["distinct"] < asked:
        print(
            f"\nnote: the images hold only {manifest['distinct']} distinct colours at {bits}-bit, "
            f"so the palette\n      has {manifest['count']}, not the {asked} asked for.",
            file=sys.stderr,
        )
    elif manifest["count"] < asked:
        print(
            f"\nnote: {asked - manifest['count']} of the {asked} colours fell together once snapped "
            f"to {bits}-bit,\n      so the palette has {manifest['count']}.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
