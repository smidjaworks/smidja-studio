"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .color import BUSY_SHARE, parse_color
from .cutout import DEFAULT_DEFRINGE, Cutout, cut_out
from .mask import DEFAULT_TOLERANCE

# A key that takes almost nothing, or almost everything, is nearly always the
# wrong key rather than an unusual picture. Say so instead of writing it out
# quietly.
NOTHING_CLEARED = 0.001
EVERYTHING_CLEARED = 0.99

_EPILOG = """\
how it decides
  A pixel is background when it matches the colour *and* can be reached from
  the edge of the image without crossing anything that does not. So keying
  white off a character drawn on a white sheet leaves the whites of their eyes
  alone -- same colour, but walled in by the outline. Pass --everywhere to drop
  the reachability half and take every matching pixel.

colour
  #2b8a3e, a name like white, or 43,138,62. Left out, it is sampled from the
  border of each image: the commonest colour around the edge.

edges
  --soft widens the match by a band in which pixels only fade rather than
  vanish, which is what an anti-aliased outline needs. --despill then takes the
  key colour back out of those part-transparent pixels, clearing the fringe a
  strong background otherwise leaves behind. --defringe does the same for the
  opaque pixels the key kept along the cut: a pale rim on a white sheet.

examples
  remove-background hero.png
  remove-background hero.png "#00ff00" --soft 40 --despill
  remove-background sprites/ white -t 24 -o out/
  remove-background hero.png magenta --everywhere --dry-run
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="remove-background",
        description="Erase a flat background colour from an image.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_key_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="image, or folder of images")
    parser.add_argument(
        "color",
        nargs="?",
        help="background colour to remove (default: sample it from the border)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output file or folder (default: cutouts/<name>.png)",
    )


def _add_key_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-t",
        "--tolerance",
        type=int,
        default=DEFAULT_TOLERANCE,
        help=(
            "how far a channel may stray from the colour and still be erased "
            f"(default: {DEFAULT_TOLERANCE})"
        ),
    )
    parser.add_argument(
        "-s",
        "--soft",
        type=int,
        default=0,
        help="fade, rather than erase, over this much further (default: 0)",
    )
    parser.add_argument(
        "--despill",
        action="store_true",
        help="take the key colour out of part-transparent edge pixels",
    )
    parser.add_argument(
        "--defringe",
        type=int,
        default=DEFAULT_DEFRINGE,
        help=(
            "rows of kept edge pixels to clear of background tint, 0 to leave "
            f"them (default: {DEFAULT_DEFRINGE})"
        ),
    )
    parser.add_argument(
        "--everywhere",
        dest="edges",
        action="store_false",
        help="remove matching pixels anywhere, not just those reachable from the edge",
    )
    parser.add_argument(
        "--border",
        type=int,
        default=1,
        help="how many pixels deep to sample the background from (default: 1)",
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--recursive", action="store_true", help="also process images in subfolders"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would be removed without writing anything",
    )
    parser.add_argument(
        "--force", action="store_true", help="overwrite an existing output"
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress per-image output"
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _validate(args)
        color = parse_color(args.color) if args.color else None
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    batch = args.input.is_dir()
    report = None if args.quiet else (lambda cut: _report(cut, batch=batch))

    try:
        cutouts = cut_out(
            args.input,
            args.output,
            color=color,
            border=args.border,
            recursive=args.recursive,
            dry_run=args.dry_run,
            force=args.force,
            on_done=report,
            tolerance=args.tolerance,
            soft=args.soft,
            despill=args.despill,
            edges=args.edges,
            defringe=args.defringe,
        )
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(cutouts, batch=batch, dry_run=args.dry_run)
    return 0


def _validate(args: argparse.Namespace) -> None:
    # The input is a file or a folder, so the check names both.
    if not args.input.exists():
        raise UsageError(f"no such file or folder: {args.input}")
    for name in ("tolerance", "soft", "defringe"):
        if getattr(args, name) < 0:
            raise UsageError(f"--{name} must be >= 0")
    if args.border < 1:
        raise UsageError("--border must be >= 1")


def _describe(cutout: Cutout) -> str:
    width, height = cutout.size
    key = "#%02x%02x%02x" % cutout.color
    soft = f", {cutout.softened} faded" if cutout.softened else ""
    return (
        f"{width}x{height}, {key}: "
        f"{cutout.cleared * 100:.0f}% cleared ({cutout.removed} pixels{soft})"
    )


def _report(cutout: Cutout, *, batch: bool) -> None:
    where = f"{cutout.path.name}: " if batch else ""
    print(f"{where}{_describe(cutout)}", file=sys.stderr)


def _summarize(cutouts: list[Cutout], *, batch: bool, dry_run: bool) -> None:
    if batch:
        cleared = sum(c.removed + c.softened for c in cutouts)
        total = sum(c.total for c in cutouts) or 1
        print(
            f"{len(cutouts)} images, {cleared / total * 100:.0f}% cleared overall",
            file=sys.stderr,
        )

    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    elif batch:
        folder = cutouts[0].output.parent
        print(f"written to {folder}", file=sys.stderr)
    else:
        print(f"written to {cutouts[0].output}", file=sys.stderr)

    _advise(cutouts)


def _advise(cutouts: list[Cutout]) -> None:
    """Point out a key that plainly did not work."""
    busy = [c for c in cutouts if c.border_off is not None and c.border_off > BUSY_SHARE]
    if busy:
        worst = max(busy, key=lambda c: c.border_off)
        name = worst.path.name if worst.path else "the image"
        key = "#%02x%02x%02x" % worst.color
        print(
            f"\nnote: the border of {len(busy)} of {len(cutouts)} image"
            f"{'s' if len(cutouts) != 1 else ''} is not one flat colour ({name}: "
            f"{worst.border_off * 100:.0f}% off\n"
            f"      its main colour), so a sampled key leaves some background behind. "
            f"Name the\n"
            f"      colour and widen the match:\n"
            f"        remove-background <input> --color '{key}' --tolerance 40",
            file=sys.stderr,
        )
    share = max(c.cleared for c in cutouts)
    if share < NOTHING_CLEARED:
        print(
            "\nnote: almost nothing matched. Check the colour, or raise "
            "--tolerance if\n      the background is not perfectly flat.",
            file=sys.stderr,
        )
    elif min(c.cleared for c in cutouts) > EVERYTHING_CLEARED:
        print(
            "\nnote: almost everything matched, so the subject went with the\n"
            "      background. Lower --tolerance.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
