"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import ImageColor

from .clean import (
    DEFAULT_HOLE_SIZE,
    DEFAULT_LEFTOVER_SIZE,
    DEFAULT_ODD_TOLERANCE,
    DEFAULT_SPECK_SIZE,
    DEFAULT_TOLERANCE,
    KINDS,
    RGB,
    Cleaned,
    CleanSettings,
)
from .earlier import others_in, refuse_other_manifest, said_others, said_taken_out
from .folder import CleanedFile, clean_files, default_output, plan

# Clearing more of a sprite than this is seldom cleaning: say so.
MUCH_CLEARED = 0.05

_EPILOG = """\
what goes
  specks     groups of up to --speck-size pixels floating apart from the
             sprite are cleared. The largest group is the sprite and stays.
  pinholes   see-through gaps of up to --hole-size pixels inside the sprite
             are filled with the commonest colour around them.
  leftovers  with --background: patches of about that colour, up to
             --leftover-size pixels, on the cut edge are cleared. One the
             sprite closes in may be the white of an eye, so it stays unless
             --enclosed is given.
  odd        with --odd: a single pixel unlike the eight around it takes the
             commonest colour of those. An eye or a glint can be one, so look
             at --dry-run first.
  A size of 0 turns its check off.

background
  About the colour that was removed: #2b8a3e, a name like white, or 43,138,62.
  It need not be exact; --tolerance is how far off still counts.

pixel art
  In an upscaled render one art pixel is a block of many. --grid auto finds the
  block size, snaps the picture to it, and counts every size in art pixels.

examples
  clean-sprites hero.png
  clean-sprites cutouts/run --background white
  clean-sprites cutouts/run --background "#00ff00" --tolerance 80 --enclosed
  clean-sprites render.png --grid auto --speck-size 2 --odd --dry-run
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clean-sprites",
        description="Take stray pixels out of a cutout.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_shape_arguments(parser)
    _add_background_arguments(parser)
    _add_odd_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="cutout, or folder of cutouts")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output file or folder (default: cleaned/<name>)",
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


def _add_shape_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--speck-size",
        type=int,
        default=DEFAULT_SPECK_SIZE,
        help=f"clear loose groups of up to this many pixels (default: {DEFAULT_SPECK_SIZE})",
    )
    parser.add_argument(
        "--hole-size",
        type=int,
        default=DEFAULT_HOLE_SIZE,
        help=f"fill enclosed gaps of up to this many pixels (default: {DEFAULT_HOLE_SIZE})",
    )
    parser.add_argument(
        "--grid",
        type=_grid,
        help="snap to a pixel grid first: auto, or the cell size in pixels",
    )


def _add_background_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-b",
        "--background",
        help="about the colour that was removed; what is left of it on the cut goes",
    )
    parser.add_argument(
        "-t",
        "--tolerance",
        type=int,
        help=(
            "how far a channel may stray from --background and still be it "
            f"(default: {DEFAULT_TOLERANCE})"
        ),
    )
    parser.add_argument(
        "--leftover-size",
        type=int,
        help=(
            "clear patches of the background of up to this many pixels "
            f"(default: {DEFAULT_LEFTOVER_SIZE})"
        ),
    )
    parser.add_argument(
        "--enclosed",
        action="store_true",
        help="clear background patches inside the sprite too, not only on the cut",
    )
    parser.add_argument(
        "--no-fringe",
        action="store_true",
        help="leave the edge pixels the background is mixed into",
    )


def _add_odd_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--odd",
        action="store_true",
        help="repaint single pixels unlike the eight around them",
    )
    parser.add_argument(
        "--odd-tolerance",
        type=int,
        help=(
            "how far a channel must stray from its neighbours to be odd "
            f"(default: {DEFAULT_ODD_TOLERANCE})"
        ),
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--recursive", action="store_true", help="also process images in subfolders"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would change without writing anything",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite an existing output, replacing what an earlier run left in its folder",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def parse_color(value: str) -> RGB:
    """Parse a colour name, hex code, or ``r,g,b`` triple. Any alpha given is dropped."""
    value = value.strip()
    if "," in value:
        try:
            parts = [int(p) for p in value.split(",")]
        except ValueError:
            raise ValueError(f"not a colour: {value!r}") from None
        if len(parts) not in (3, 4) or not all(0 <= p <= 255 for p in parts):
            raise ValueError(f"not a colour: {value!r}")
        return parts[0], parts[1], parts[2]
    try:
        rgb = ImageColor.getrgb(value)
    except ValueError:
        raise ValueError(f"not a colour: {value!r}") from None
    return rgb[0], rgb[1], rgb[2]


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        settings = _prepare(args)
        output = args.output or default_output(args.input)
        pairs = plan(args.input, output, recursive=args.recursive)
        if args.input.is_dir():
            refuse_other_manifest(output)
            _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
        else:
            _refuse_existing(pairs[0][1], dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    batch = args.input.is_dir()
    report = None if args.quiet else (lambda done: _report(done, batch=batch))
    gone: list[int] = []

    try:
        results = clean_files(
            args.input,
            output,
            settings,
            recursive=args.recursive,
            dry_run=args.dry_run,
            replace=args.force,
            on_replaced=gone.append,
            on_done=report,
        )
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(results, output, batch=batch, dry_run=args.dry_run, gone=sum(gone))
        if batch and not args.dry_run:
            _note_others(results, output, recursive=args.recursive)
        _advise(results, settings)
    return 0


# The knobs only one check reads, with the flag that turns it on. Set without it they are
# refused rather than ignored.
_NEEDS = {
    "tolerance": "background",
    "leftover_size": "background",
    "enclosed": "background",
    "no_fringe": "background",
    "odd_tolerance": "odd",
}


def _prepare(args: argparse.Namespace) -> CleanSettings:
    """The settings asked for, checked."""
    # The input is a file or a folder, so the check names both.
    if not args.input.exists():
        raise UsageError(f"no such file or folder: {args.input}")
    for name, owner in _NEEDS.items():
        value = getattr(args, name)
        given = value is not None and value is not False  # a 0 was given
        if given and not getattr(args, owner):
            raise UsageError(f"--{name.replace('_', '-')} needs --{owner}")
    for name in ("speck_size", "hole_size", "leftover_size"):
        if (getattr(args, name) or 0) < 0:
            raise UsageError(f"--{name.replace('_', '-')} must be >= 0")
    for name in ("tolerance", "odd_tolerance"):
        if not 0 <= (getattr(args, name) or 0) <= 255:
            raise UsageError(f"--{name.replace('_', '-')} must be between 0 and 255")
    return CleanSettings(
        speck_size=args.speck_size,
        hole_size=args.hole_size,
        background=parse_color(args.background) if args.background else None,
        tolerance=_or(args.tolerance, DEFAULT_TOLERANCE),
        leftover_size=_or(args.leftover_size, DEFAULT_LEFTOVER_SIZE),
        fringe=not args.no_fringe,
        enclosed=args.enclosed,
        odd=args.odd,
        odd_tolerance=_or(args.odd_tolerance, DEFAULT_ODD_TOLERANCE),
        grid=args.grid,
    )


def _or(value: int | None, default: int) -> int:
    return default if value is None else value


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if output.is_file():
        raise UsageError(f"{output} is a file, not a folder")
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


_WORDS = {
    "leftover": ("leftover", "leftovers", "cleared"),
    "speck": ("speck", "specks", "cleared"),
    "pinhole": ("pinhole", "pinholes", "filled"),
    "odd": ("odd pixel", "odd pixels", "repainted"),
}


def _said(results: list[Cleaned]) -> str:
    """What was found, kind by kind: ``2 specks cleared (5 px), 1 pinhole filled (1 px)``."""
    parts = []
    for kind in KINDS:
        count = sum(done.count(kind) for done in results)
        if count:
            one, many, did = _WORDS[kind]
            pixels = sum(done.pixels(kind) for done in results)
            parts.append(f"{count} {one if count == 1 else many} {did} ({pixels} px)")
    return ", ".join(parts) or "nothing stray"


def _report(done: CleanedFile, *, batch: bool) -> None:
    where = f"{done.source.name}: " if batch else ""
    width, height = done.cleaned.image.size
    grid = f", {done.cleaned.grid.cell}px grid" if done.cleaned.grid else ""
    print(f"{where}{width}x{height}{grid}: {_said([done.cleaned])}", file=sys.stderr)


def _summarize(
    results: list[CleanedFile], output: Path, *, batch: bool, dry_run: bool, gone: int
) -> None:
    if batch:
        said = _said([done.cleaned for done in results])
        print(f"{len(results)} images: {said}", file=sys.stderr)
    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        print(f"written to {output if batch else results[0].output}", file=sys.stderr)


def _note_others(results: list[CleanedFile], output: Path, *, recursive: bool) -> None:
    known = [path for done in results for path in (done.source, done.output)]
    others = others_in(output, known, recursive=recursive)
    if others:
        print(said_others(others, output), file=sys.stderr)


def _advise(results: list[CleanedFile], settings: CleanSettings) -> None:
    """Point out a clean that could not work, went too far, or left something to decide."""
    uncut = [done for done in results if not done.cut]
    if uncut:
        print(
            f"\nnote: {len(uncut)} of {len(results)} with nothing see-through "
            f"({uncut[0].source.name}), so the background is\n"
            f"      still there and nothing floats apart from it. Cut it first:\n"
            f"        remove-background <input>",
            file=sys.stderr,
        )
    if settings.grid == "auto" and any(done.cleaned.grid is None for done in results):
        print(
            "\nnote: no pixel grid found in some images, so they were cleaned pixel by pixel. "
            "If\n      you can see the blocks, count one and name its size: --grid 8",
            file=sys.stderr,
        )
    most = max(results, key=lambda done: done.cleaned.cleared)
    if most.cleaned.cleared > MUCH_CLEARED:
        print(
            f"\nnote: {most.cleaned.cleared * 100:.0f}% of {most.source.name} went, a lot for "
            f"stray pixels. If part of the\n      sprite is missing, lower --speck-size"
            f"{', --leftover-size or --tolerance' if settings.background else ''}.",
            file=sys.stderr,
        )
    enclosed = sum(done.cleaned.enclosed for done in results)
    if enclosed:
        print(
            f"\nnote: {enclosed} background-coloured "
            f"{'patches' if enclosed != 1 else 'patch'} inside the sprite stayed, since eyes "
            f"and teeth\n      look the same. To clear them too: --enclosed",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
