"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .color import BUSY_SHARE, SAMPLE_FROM, parse_color, to_hex
from .cutout import (
    DEFAULT_DEFRINGE,
    DEFAULT_METHOD,
    METHODS,
    Cutout,
    cut_out,
    default_output,
    others_in,
    plan,
)
from .mask import (
    DEFAULT_HALO_TOLERANCE,
    DEFAULT_HALO_WIDTH,
    DEFAULT_OUTLINE_DARK,
    DEFAULT_OUTLINE_GAP,
    DEFAULT_TOLERANCE,
)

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
  border of each image: the commonest colour around the edge. For a picture
  whose subject stands on the lower edge, --sample-from top reads it along the
  top alone.

methods
  smooth (the default) is the key above, for anti-aliased pictures and video
  frames: it fades and defringes the edge. The others never fade a pixel --
  each is kept as it was or cleared -- which is what pixel art needs.
    pixel    the same match, with hard edges
    checker  both colours of a painted transparency checkerboard, sampled
    outline  everything outside the sprite's dark outline, whatever colour
             the background is (--outline-dark, --outline-gap)
    halo     pixel, then the pale rim left on the cut is repainted with the
             sprite's own neighbouring colours (--halo-width, --halo-tolerance)
  --grid auto first snaps an upscaled render to the pixel grid it was drawn
  on, one flat colour per art pixel, so the blur between blocks goes too.

edges
  --soft widens the match by a band in which pixels only fade rather than
  vanish, which is what an anti-aliased outline needs. --despill then takes the
  key colour back out of those part-transparent pixels, clearing the fringe a
  strong background otherwise leaves behind. --defringe does the same for the
  opaque pixels the key kept along the cut: a pale rim on a white sheet. All
  three are the smooth method's alone.

examples
  remove-background hero.png
  remove-background hero.png "#00ff00" --soft 40 --despill
  remove-background sprites/ white -t 24 -o out/
  remove-background hero.png magenta --everywhere --dry-run
  remove-background render.png -m pixel --grid auto -t 32
  remove-background render.png -m halo --grid auto --halo-width 1
  remove-background renders/ -m outline --outline-dark 80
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
        help="output file or folder (default: cutouts/<name>.png, or cutouts/<folder name>)",
    )


def _grid(value: str) -> str | int:
    """``auto`` or a cell size, as --grid takes it."""
    if value == "auto":
        return value
    try:
        cell = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected 'auto' or a cell size, not {value!r}") from None
    if cell < 1:
        raise argparse.ArgumentTypeError("a cell size must be at least 1")
    return cell


def _add_key_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-m",
        "--method",
        choices=METHODS,
        default=DEFAULT_METHOD,
        help=f"how the background is told from the sprite (default: {DEFAULT_METHOD})",
    )
    parser.add_argument(
        "--grid",
        type=_grid,
        help="snap to a pixel grid first: auto, or the cell size in pixels (not with smooth)",
    )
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
        help=(
            "rows of kept edge pixels to clear of background tint, 0 to leave "
            f"them (default: {DEFAULT_DEFRINGE} with smooth)"
        ),
    )
    parser.add_argument(
        "--halo-width",
        type=int,
        help=f"halo: rows of kept pixels to repaint (default: {DEFAULT_HALO_WIDTH})",
    )
    parser.add_argument(
        "--halo-tolerance",
        type=int,
        help=(
            "halo: how near the key a kept pixel may be and count as halo "
            f"(default: {DEFAULT_HALO_TOLERANCE})"
        ),
    )
    parser.add_argument(
        "--outline-dark",
        type=int,
        help=(
            "outline: how dark, 0-255, a pixel must be to count as outline "
            f"(default: {DEFAULT_OUTLINE_DARK})"
        ),
    )
    parser.add_argument(
        "--outline-gap",
        type=int,
        help=(
            "outline: close breaks in the outline up to twice this many pixels "
            f"wide (default: {DEFAULT_OUTLINE_GAP})"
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
    parser.add_argument(
        "--sample-from",
        choices=SAMPLE_FROM,
        default=SAMPLE_FROM[0],
        help=(
            "which edges to sample the background from: all of them, or the top alone, for a "
            "subject that stands on the lower edge (default: all)"
        ),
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
        "--force",
        action="store_true",
        help="overwrite an existing output, replacing what an earlier run left in its folder",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _validate(args)
        color = parse_color(args.color) if args.color else None
        batch = args.input.is_dir()
        output = args.output or default_output(args.input)
        pairs = plan(args.input, output, recursive=args.recursive)  # two images, one cutout?
        if batch:
            _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
        else:
            _refuse_existing(pairs[0][1], dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = None if args.quiet else (lambda cut: _report(cut, batch=batch))

    try:
        cutouts = cut_out(
            args.input,
            output,
            color=color,
            border=args.border,
            sample_from=args.sample_from,
            recursive=args.recursive,
            dry_run=args.dry_run,
            force=args.force,
            on_done=report,
            **_key_options(args),
        )
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(cutouts, output, batch=batch, dry_run=args.dry_run, args=args)
    return 0


# The knobs only one method reads, with the method that reads them. Left unset
# they take the library's defaults; set for another method they are refused.
_METHOD_ONLY = {
    "halo_width": "halo",
    "halo_tolerance": "halo",
    "outline_dark": "outline",
    "outline_gap": "outline",
}


def _key_options(args: argparse.Namespace) -> dict:
    options = {
        "method": args.method,
        "tolerance": args.tolerance,
        "edges": args.edges,
    }
    if args.method == "smooth":
        options.update(soft=args.soft, despill=args.despill, defringe=args.defringe)
    else:
        options["grid"] = args.grid
    for name in _METHOD_ONLY:
        if getattr(args, name) is not None:
            options[name] = getattr(args, name)
    return options


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if output.is_file():
        raise UsageError(f"{output} is a file, not a folder")
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(f"{output} is not empty; pass --force to write into it anyway")


def _validate(args: argparse.Namespace) -> None:
    # The input is a file or a folder, so the check names both.
    if not args.input.exists():
        raise UsageError(f"no such file or folder: {args.input}")
    for name in ("tolerance", "soft", "defringe", "halo_width", "halo_tolerance", "outline_gap"):
        value = getattr(args, name)
        if value is not None and value < 0:
            raise UsageError(f"--{name.replace('_', '-')} must be >= 0")
    if args.outline_dark is not None and not 0 <= args.outline_dark <= 255:
        raise UsageError("--outline-dark must be between 0 and 255")
    if args.border < 1:
        raise UsageError("--border must be >= 1")
    if args.sample_from != "all" and args.color:
        raise UsageError("--sample-from is for a colour that is sampled; leave the colour out")
    _validate_method(args)


def _validate_method(args: argparse.Namespace) -> None:
    """Refuse a flag the chosen method would ignore, rather than ignore it."""
    method = args.method
    if method == "smooth":
        if args.grid is not None:
            raise UsageError("--grid needs a hard method: --method pixel, checker, outline or halo")
    else:
        smooth_only = {
            "--soft": args.soft,
            "--despill": args.despill,
            "--defringe": args.defringe,
        }
        for flag, value in smooth_only.items():
            if value:
                raise UsageError(
                    f"{flag} is the smooth method's; --method {method} never fades a pixel"
                )
    for name, owner in _METHOD_ONLY.items():
        if getattr(args, name) is not None and method != owner:
            raise UsageError(f"--{name.replace('_', '-')} needs --method {owner}")
    if method in ("checker", "outline") and args.color:
        what = "samples both its colours" if method == "checker" else "keys no colour"
        raise UsageError(f"--method {method} {what}; leave the colour out")
    if method in ("checker", "outline") and args.sample_from != "all":
        raise UsageError(f"--sample-from is not for --method {method}")
    if method == "outline" and not args.edges:
        raise UsageError("--method outline always works from the edge; drop --everywhere")


def _describe(cutout: Cutout) -> str:
    width, height = cutout.size
    if cutout.color is None:  # outline keys no colour
        key = ""
    elif len(cutout.color) == 2:  # checker keys two
        key = ", " + "/".join(to_hex(c) for c in cutout.color)
    else:
        key = ", " + to_hex(cutout.color)
    how = ""
    if cutout.method != "smooth":
        how = f", {cutout.method}"
        if cutout.grid is not None:
            how += f", {cutout.grid.cell}px grid"
    soft = f", {cutout.softened} faded" if cutout.softened else ""
    repainted = f", {cutout.repainted} repainted" if cutout.repainted else ""
    return (
        f"{width}x{height}{key}{how}: "
        f"{cutout.cleared * 100:.0f}% cleared ({cutout.removed} pixels{soft}{repainted})"
    )


def _report(cutout: Cutout, *, batch: bool) -> None:
    where = f"{cutout.path.name}: " if batch and cutout.path else ""
    print(f"{where}{_describe(cutout)}", file=sys.stderr)


def _summarize(
    cutouts: list[Cutout], output: Path, *, batch: bool, dry_run: bool, args: argparse.Namespace
) -> None:
    if batch:
        cleared = sum(c.removed + c.softened for c in cutouts)
        total = sum(c.total for c in cutouts) or 1
        print(
            f"{len(cutouts)} images, {cleared / total * 100:.0f}% cleared overall",
            file=sys.stderr,
        )

    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        print(f"written to {output if batch else cutouts[0].output}", file=sys.stderr)
        if batch:
            _note_others(len(others_in(output, cutouts, recursive=args.recursive)), output)

    _advise(cutouts, args)


def _note_others(count: int, output: Path) -> None:
    """Pictures no manifest of this command names are never deleted (an earlier version of it
    wrote none), so say they are there: the next step would take them for frames."""
    if count:
        print(
            f"\nnote: {count} other picture{'s are' if count != 1 else ' is'} in {output}. No "
            f"manifest says this\n      command wrote {'them' if count != 1 else 'it'}, so "
            f"{'they stay' if count != 1 else 'it stays'}; delete by hand what an earlier run left.",
            file=sys.stderr,
        )


def _advise(cutouts: list[Cutout], args: argparse.Namespace) -> None:
    """Point out a key that plainly did not work, or a method that would serve better."""
    busy = [c for c in cutouts if c.border_off is not None and c.border_off > BUSY_SHARE]
    if busy:
        worst = max(busy, key=lambda c: c.border_off or 0.0)
        name = worst.path.name if worst.path else "the image"
        off = worst.border_off or 0.0
        key = worst.color
        named = to_hex(key) if key is not None and len(key) == 3 else "<colour>"
        print(
            f"\nnote: the border of {len(busy)} of {len(cutouts)} image"
            f"{'s' if len(cutouts) != 1 else ''} is not one flat colour ({name}: "
            f"{off * 100:.0f}% off\n"
            f"      its main colour), so a sampled key leaves some background behind. "
            f"Name the\n"
            f"      colour and widen the match:\n"
            f"        remove-background <input> '{named}' --tolerance 40",
            file=sys.stderr,
        )
    if args.grid == "auto":
        missed = [c for c in cutouts if c.grid is None]
        if missed:
            print(
                f"\nnote: no pixel grid found in {len(missed)} of {len(cutouts)} image"
                f"{'s' if len(cutouts) != 1 else ''}, so "
                f"{'they were' if len(missed) != 1 else 'it was'} keyed pixel by pixel. "
                f"If you can\n      see the blocks, count one and name its size:\n"
                f"        remove-background <input> --method {args.method} --grid 8",
                file=sys.stderr,
            )
    blocky = [c.blocky for c in cutouts if c.blocky]
    if blocky and len(blocky) * 2 >= len(cutouts):
        print(
            f"\nnote: {'these look' if len(cutouts) != 1 else 'this looks'} like "
            f"upscaled pixel art ({max(set(blocky), key=blocky.count)}px blocks), which "
            f"the smooth key\n      fades at every block edge. Key it hard on its grid:\n"
            f"        remove-background <input> --method pixel --grid auto",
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
