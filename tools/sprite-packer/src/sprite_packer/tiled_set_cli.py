"""Command line entry point of tiled-set (``tiled_set.py``)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cli import UsageError
from .tiled_list import read_tiled_list
from .tiled_set import WIDE, Plan, TiledSetMade, TilesetMade, plan_tiled_set, write_tiled_set

# How many new or taken away tiles a tileset's line names.
MOST_NAMED = 8

_EPILOG = """\
the list
  A JSON file. Its paths are read from where the file lies:
    {
      "tilesets": [
        {"name": "grounds", "tile": [60, 60], "tiles": [
          {"name": "pass", "picture": "art/pass.png", "at": [0, 840],
           "collision": "solid"},
          {"name": "ledge", "picture": "art/ledge.png", "at": [60, 0],
           "collision": "one_way"}]},
        {"name": "things", "align": "bottom", "pictures": [
          {"picture": "art/chest.png", "class": "chest"},
          {"picture": "art/wolf.png", "rect": [0, 0, 160, 110],
           "class": "wolf", "properties": {"left": 300}},
          {"folder": "art/snow", "class": "loose"}]}
      ],
      "project": "dungeons",
      "enums": [{"name": "rope_side", "values": ["left", "right"]}],
      "types": [
        {"name": "wolf", "color": "#6fb8ff", "fields": {"left": 300}},
        {"name": "rope", "fields":
          {"side": {"type": "rope_side", "value": "right"}}}
      ]
    }

tilesets
  With "tiles", each is cut out of its picture at "at" (x, y), one "tile"
  large, and all are laid side by side into <name>.png beside <name>.tsj. A
  tile's class is its name. "collision": "solid" or "one_way" marks it so and
  gives it a box.
  With "pictures", every tile is a picture where it lies, or the "rect"
  (x, y, width, height) of one; nothing is copied. "folder" takes every
  picture directly in it but those named on their own. "align" says which
  point of a tile stands on an object's point (bottom, topleft, center, ...).

types
  "enums" and "types" go into <project>.tiled-project. A value gives its own
  type: true, 3, 3.0 or "text"; {"type": T, "value": V} says it, where T is
  bool, int, float, string, color, file, object or an enum of the list. A
  tile's property named like a field of its class is written as that field is.

run again
  Maps point at tiles by their ids, and an id once given never means another
  tile. A ground is known by its name, a picture by its path and rect: one
  still in the list keeps its id, one put back gets its old id, a new one gets
  an id no tile ever had, and a ground taken away leaves its place empty. The
  ids are kept in the tileset, as its property "tile_ids": leave it there.
  What was set in Tiled stays where the list says nothing of it (terrain sets,
  animations, shapes, a class, properties, other types), and so does what the
  list says no longer. Where the list says something else it wins, and the
  summary names what it replaced.
  --force writes over this command's own files only. One it did not write is
  never written over: move it away, or give the tileset another name.
  A list with anything wrong writes nothing, and every problem is said.

examples
  tiled-set levels/tiled_set.json
  tiled-set levels/tiled_set.json --dry-run
  tiled-set levels/tiled_set.json --force
  tiled-set levels/tiled_set.json -o maps
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tiled-set",
        description="Write tilesets and a project's types for Tiled, as a JSON file says.",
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
        "-o", "--output", type=Path, help="folder to write into (default: the list's own)"
    )


def _add_run_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--this-computer",
        action="store_true",
        help="refuse a list that names a folder or a picture on another computer (//host/share)",
    )
    parser.add_argument("--json", action="store_true", help="print what was made as JSON")


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dry-run", action="store_true", help="say what would be written; write nothing"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write over this command's own files; tiles keep their ids",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="no summary")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        listed = read_tiled_list(args.input, this_computer=args.this_computer)
        planned = plan_tiled_set(listed, args.output)
        _refuse_existing(planned, dry_run=args.dry_run, force=args.force)
        done = write_tiled_set(planned, dry_run=args.dry_run)
    except ValueError as exc:  # UsageError and ListError are two
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(done))  # ASCII: a console may have no code for a tile's name
    if not args.quiet:
        _summarize(done, dry_run=args.dry_run)
        _advise(planned, done)
    return 0


def _refuse_existing(planned: Plan, *, dry_run: bool, force: bool) -> None:
    if dry_run or force:
        return
    there = [file.path.name for file in planned.files if file.there]
    if there:
        raise UsageError(
            f"{_listed(there)} {'is' if len(there) == 1 else 'are'} already in "
            f"{planned.output}; pass --force to write over "
            f"{'it' if len(there) == 1 else 'them'} (tiles keep their ids, and a project keeps "
            "what this list does not name)"
        )


def _summarize(done: TiledSetMade, *, dry_run: bool) -> None:
    for tileset in done["tilesets"]:
        print(_tileset_line(tileset), file=sys.stderr)
        _say_replaced(tileset["replaced"])
    if done["project"] is not None:
        enums, types = _counted(done["enums"], "enum"), _counted(done["types"], "type")
        print(f"{done['project']}: {enums}, {types}", file=sys.stderr)
        _say_replaced(done["project_replaced"])
    changed = _listed(done["written"])
    if not changed:
        print(f"nothing changed in {done['output']}", file=sys.stderr)
    elif dry_run:
        print(f"dry run: nothing written; {changed} would be", file=sys.stderr)
    else:
        print(f"written to {done['output']}: {changed}", file=sys.stderr)


def _say_replaced(replaced: list[str]) -> None:
    """What the file said before and does not now, a line each."""
    if not replaced:
        return
    print("  replaced or taken out, as it was in the file:", file=sys.stderr)
    for one in replaced[:MOST_NAMED]:
        print(f"    {one}", file=sys.stderr)
    if len(replaced) > MOST_NAMED:
        print(f"    and {len(replaced) - MOST_NAMED} more (--json has all)", file=sys.stderr)


def _tileset_line(tileset: TilesetMade) -> str:
    said = [f"{tileset['file']}: {_counted(tileset['tiles'], 'tile')}"]
    new, back, gone = tileset["new"], tileset["back"], tileset["taken_away"]
    if len(new) == tileset["tiles"]:
        said.append("all new")
    elif new:
        said.append(f"{len(new)} new ({_listed(new)})")
    if back:
        said.append(f"{len(back)} back under the old id ({_listed(back)})")
    if gone:
        said.append(f"{len(gone)} taken away ({_listed(gone)})")
    return ", ".join(said)


def _advise(planned: Plan, done: TiledSetMade) -> None:
    if any(tileset["taken_away"] for tileset in done["tilesets"]):
        print(
            "note: a map that still uses a tile taken away shows nothing there; put back into\n"
            "      the list later, the tile gets its old id again.",
            file=sys.stderr,
        )
    for name in planned.wide:
        print(
            f"note: {name} is over {WIDE} pixels wide, more than many graphics cards take;\n"
            "      a second tileset would keep both within it.",
            file=sys.stderr,
        )


def _listed(names: list[str]) -> str:
    more = len(names) - MOST_NAMED
    said = ", ".join(names[:MOST_NAMED])
    return said if more <= 0 else f"{said} and {more} more"


def _counted(count: int, what: str) -> str:
    return f"{count} {what}{'' if count == 1 else 's'}"


if __name__ == "__main__":
    raise SystemExit(main())
