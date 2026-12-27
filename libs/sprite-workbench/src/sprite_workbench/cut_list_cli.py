"""Command line entry point of cut-list (:mod:`sprite_workbench.cut_list`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cut_list import (
    AT_ONCE,
    MOST_AT_ONCE,
    CutList,
    ListDone,
    PieceDone,
    cut_list,
    read_list,
    there_already,
)

_EPILOG = """\
the list
  A JSON file. Its folders are read from where the file lies:
    {
      "pictures": "pictures",
      "output": "art/inn",
      "cut": {"tolerance": 60, "halo_width": 3, "halo_tolerance": 128},
      "pieces": [
        {"name": "counter", "picture": "80ad936c.png", "size": "304x208"},
        {"name": "people/guest", "size": "x125", "trim": true},
        {"name": "sacks", "size": 151, "shadows": ["#017401"]},
        {"name": "night", "size": "1216x832", "cut": false}
      ]
    }
  A piece is written as <output>/<name>.png, a folder in its name made. Its
  picture is <name>.png when it names none. A "note", for whoever reads the
  file, may stand at the top and in a piece.

settings
  Each may stand at the top, for every piece, and in a piece, for it alone;
  in cut, inside and edge a piece changes only what it names.
    cut         color (read off the top and the bottom when left out),
                sample_from (all or top), method (halo, pixel, smooth),
                tolerance (60), halo_width (2) and halo_tolerance (128) for
                halo, everywhere (true); false cuts nothing
    inside      tolerance (60) and leftover_size (4000): background left in
                gaps the piece closes in; false leaves what is left
    edge        the same (90 and 400), for background left along the cut
    shadows     drawn shadows to take out: colours, or
                {"color": "#480c60", "tolerance": 22}
    speck_size  loose parts of up to this many pixels go; every one but the
                largest when left out, so say a small number (60) for a piece
                made of several parts
    trim        cut to the piece; the canvas stays as it is when left out
    inset       then this many pixels off each side, or
                [left, top, right, bottom]
    size        a width (512) or a height ("x300"), and the other side follows;
                "230x26" stretches the piece to both
    resample    nearest (the default) or smooth
  To keep a patch of the background's colour that belongs to the piece, say
  both "cut": {"everywhere": false} and "inside": false.

what it writes over
  A piece that is there already is refused unless the list says
  "overwrite": true, or --force is given.

what became of each
  A line per piece when it is done. A piece worth a second look has a note:
  hardly anything was cut, or left, much of its edge is there still, or a good
  part of it went as loose parts. One that fails does not stop the others. The
  end names the ones with a note, the ones that failed and the ones left when
  the time was up; with either of the last two the exit code is 1.

examples
  cut-list inn.json
  cut-list inn.json --only sacks --only counter
  cut-list inn.json --only sacks --keep-steps steps
  cut-list inn.json --dry-run
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cut-list",
        description="Cut a list of pictures into game pieces, as a JSON file says.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_run_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="the list, a JSON file")
    parser.add_argument(
        "-o", "--output", type=Path, help="folder to write into, instead of the one the list names"
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="NAME",
        help="cut this piece alone; repeat it for more",
    )


def _add_run_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--keep-steps",
        type=Path,
        metavar="FOLDER",
        help="keep what each step made of each piece in this folder, to find a fault",
    )
    parser.add_argument(
        "--at-once",
        type=int,
        default=AT_ONCE,
        metavar="N",
        help=f"how many pieces are cut at a time (default: {AT_ONCE})",
    )
    parser.add_argument(
        "--minutes",
        type=float,
        metavar="N",
        help="begin no further piece after this long, and name the ones left",
    )
    parser.add_argument(
        "--this-computer",
        action="store_true",
        help="refuse a list that names a folder or a picture on another computer (//host/share)",
    )
    parser.add_argument(
        "--json", action="store_true", help="print what became of every piece as JSON"
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dry-run", action="store_true", help="do the work and say what came of it; write nothing"
    )
    parser.add_argument("--force", action="store_true", help="write over pieces already there")
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="say only which pieces failed or were left",
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _validate(args)
        listed = read_list(args.input, output=args.output, this_computer=args.this_computer)
        count = len(listed.only(args.only))
        if not args.quiet:
            _say(f"{_counted(count)}, {min(args.at_once, count)} at a time")
            if args.dry_run:
                _say_what_is_there(listed, args.only)
        done = cut_list(
            listed,
            only=args.only,
            steps=args.keep_steps,
            overwrite=args.force,
            dry_run=args.dry_run,
            at_once=args.at_once,
            seconds=None if args.minutes is None else args.minutes * 60,
            on_done=None if args.quiet else (lambda piece: _say(_described(piece, listed))),
        )
    except ValueError as exc:  # UsageError and ListError are two
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("error: stopped; the pieces cut so far are written", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(done))  # ASCII: a console may have no code for a piece's name
    if args.quiet:
        _say_what_failed(done)
    else:
        _say(summary(done, dry_run=args.dry_run))
    return 1 if done["refused"] or done["left"] else 0


def _validate(args: argparse.Namespace) -> None:
    if not 1 <= args.at_once <= MOST_AT_ONCE:
        raise UsageError(f"--at-once must be 1 to {MOST_AT_ONCE}")
    if args.minutes is not None and args.minutes <= 0:
        raise UsageError("--minutes must be more than 0")


def _say(words: str) -> None:
    print(words, file=sys.stderr)


def _say_what_is_there(listed: CutList, only: list[str]) -> None:
    there = there_already(listed.only(only), listed.output)
    if there:
        _say(f"{_counted(len(there))} there already in {listed.output}: {', '.join(there)}")


def _say_what_failed(done: ListDone) -> None:
    """What ``--quiet`` still says: the pieces that are not there now."""
    for piece in done["pieces"]:
        if "error" in piece:
            _say(f"error: {piece['name']}: {piece['error']}")
    if done["left"]:
        _say(f"error: {_left(done)}")


def _counted(count: int) -> str:
    return f"{count} piece{'' if count == 1 else 's'}"


def _described(piece: PieceDone, listed: CutList) -> str:
    """A piece's line: its name, its size, and how it was made or why it was not."""
    width = max(len(one.name) for one in listed.pieces)
    name = piece["name"].ljust(width)
    if "error" in piece:
        return f"{name}  refused: {piece['error']}"
    size = "x".join(str(side) for side in piece.get("size", []))
    color, shadows = piece.get("color"), piece.get("shadows", 0)
    said = [f"cut {color}" if color else "not cut"]
    if shadows:
        said.append(f"{shadows} shadow{'' if shadows == 1 else 's'}")
    if piece.get("trimmed"):
        said.append("trimmed")
    if "note" in piece:
        said.append(piece["note"])
    return f"{name}  {size:<9}  {', '.join(said)}"


def summary(done: ListDone, *, dry_run: bool = False) -> str:
    """The run's last line: how many pieces were written where, and which were not."""
    begun = len(done["pieces"])
    if dry_run:
        said = f"dry run: nothing written, {_counted(begun)} tried"
    else:
        said = f"{done['written']} of {_counted(begun)} written to {done['output']}"
    if done["refused"]:
        said += f", {len(done['refused'])} refused: {', '.join(done['refused'])}"
    if done["noted"]:
        said += f"\n{_counted(len(done['noted']))} worth a look: {', '.join(done['noted'])}"
    if done["left"]:
        said += f"\n{_left(done)}"
    return said


def _left(done: ListDone) -> str:
    names = ", ".join(done["left"])
    return f"{_counted(len(done['left']))} left when the time was up: {names}"


if __name__ == "__main__":
    raise SystemExit(main())
