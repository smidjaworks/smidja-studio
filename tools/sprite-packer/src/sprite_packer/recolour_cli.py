"""Command line entry point of recolour-sprites."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .cli import UsageError, _require_directory
from .earlier import (
    others_in,
    refuse_other_manifest,
    refuse_source,
    said_others,
    said_taken_out,
)
from .images import SORTS, find_images
from .recolour import (
    GroupTable,
    Look,
    RecolourManifest,
    check_look,
    check_table,
    folder_groups,
    recolour_folder,
)

PROGRESS_INTERVAL_S = 0.25

_EPILOG = """\
groups
  A sprite's hair is a ramp of colours, dark to light. --groups reads every
  opaque pixel of the folder as one set and prints its colour groups as JSON:
  the set's colours as shades, gathered by hue into groups (g1, g2, ... most
  pixels first), with blacks, greys and whites in groups of their own. A pixel
  belongs to the group of the shade nearest to its colour. Nothing is written.

look
  --look FILE says what happens to which group:
    {"groups": {"g2": {"hue": 120}, "g4": {"target": "#3d6fd1"}}}
  hue turns the group's hue by degrees (-180 to 180), saturation multiplies
  its chroma (1 leaves it), lightness shifts it (-100 to 100). target takes the
  group to that colour and keeps each shade's step in lightness, so the
  shading stays; with "flat": true it is one flat colour instead. A group the
  look does not name comes out byte for byte as it went in, and alpha is never
  touched. The look may carry the "table" its ids come from (what --groups
  printed, perhaps edited); without one the groups are found again.

examples
  recolour-sprites cutouts/fox --groups
  recolour-sprites cutouts/fox --groups > fox-groups.json
  recolour-sprites cutouts/fox --look blue-robe.json -o cutouts/fox-blue
  recolour-sprites cutouts/fox --look blue-robe.json --dry-run
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recolour-sprites",
        description="Find a folder of frames' colour groups, or write a recoloured copy of it.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_look_arguments(parser)
    _add_reading_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="folder of frames")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="folder for the recoloured copy (default: recoloured/<folder name>)",
    )


def _add_look_arguments(parser: argparse.ArgumentParser) -> None:
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument(
        "--groups",
        action="store_true",
        help="print the folder's colour groups as JSON and write nothing",
    )
    what.add_argument(
        "--look",
        type=Path,
        metavar="FILE",
        help="a JSON file saying what happens to which group; writes the copy",
    )


def _add_reading_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order: natural (frame_9 before frame_10), name, mtime, none",
    )
    parser.add_argument("--recursive", action="store_true", help="also read images in subfolders")


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what the look would change without writing anything",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into a non-empty folder, replacing the frames an earlier run left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None

    last = 0.0

    def report(done: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and done < total:
            return
        last = now
        print(f"\r  read {done}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _require_directory(args.input, "folder")
        look, table = _read_look(args.look)
        output = args.output or Path("recoloured") / args.input.resolve().name
        if look is not None:
            refuse_source(args.input, output, find_images(args.input, recursive=args.recursive))
            refuse_other_manifest(output)
            _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        if look is None:
            _print_groups(args)
        else:
            _write_copy(args, look, table, output)
    except ValueError as exc:
        print(f"\rerror: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1
    return 0


def _print_groups(args: argparse.Namespace) -> None:
    found = folder_groups(
        args.input,
        recursive=args.recursive,
        sort=args.sort,
        on_progress=_make_progress(args.quiet),
    )
    print(json.dumps(found, indent=2))
    if not args.quiet:
        _summarize_groups(found)


def _write_copy(
    args: argparse.Namespace, look: Look, table: GroupTable | None, output: Path
) -> None:
    gone: list[int] = []
    manifest = recolour_folder(
        args.input,
        output,
        look,
        table=table,
        dry_run=args.dry_run,
        replace=args.force,
        on_replaced=gone.append,
        recursive=args.recursive,
        sort=args.sort,
        on_progress=_make_progress(args.quiet),
    )
    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run, gone=sum(gone))
        if not args.dry_run:
            _note_others(args, manifest, output)


def _read_look(path: Path | None) -> tuple[Look | None, GroupTable | None]:
    """The look in ``path`` and the table it carries, if any; neither for --groups."""
    if path is None:
        return None, None
    if not path.is_file():
        raise UsageError(f"no such file: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise UsageError(f"{path} is not JSON: {exc}") from None
    carried = raw.get("table") if isinstance(raw, dict) else None
    table = check_table(carried) if carried is not None else None
    return check_look(raw, table), table


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


def _summarize_groups(table: GroupTable) -> None:
    groups = table["groups"]
    print(
        f"\r{len(groups)} groups in {table['frames']} frames "
        f"({table['colours']} colours, {table['pixels']} opaque pixels)",
        file=sys.stderr,
    )
    for group in groups:
        shades = len(group["shades"])
        print(
            f"  {group['id']:<4}{group['tone']:<8}{group['colour']}  "
            f"{shades} shade{'s' if shades != 1 else ''}, {group['count']} px",
            file=sys.stderr,
        )
    if table["reduced"]:
        print(
            "note: more colours than are read one by one; they were counted at 5 bits a\n"
            f"      channel ({table['colours']}) and the {table['considered']} commonest "
            "gathered into shades.",
            file=sys.stderr,
        )
    if table["merged"]:
        print(
            f"note: {table['merged']} small groups were folded into their nearest.",
            file=sys.stderr,
        )


def _summarize(manifest: RecolourManifest, output: Path, *, dry_run: bool, gone: int) -> None:
    moved = ", ".join(manifest["look"]["groups"]) or "no group"
    touched = sum(1 for file in manifest["files"] if file["changed"])
    pixels = sum(file["changed"] for file in manifest["files"])
    print(
        f"\r{manifest['count']} frames recoloured ({moved}): "
        f"{pixels} pixels changed in {touched} of them",
        file=sys.stderr,
    )
    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        print(f"written to {output}", file=sys.stderr)


def _note_others(args: argparse.Namespace, manifest: RecolourManifest, output: Path) -> None:
    read = find_images(args.input, recursive=args.recursive)
    written = [output / file["file"] for file in manifest["files"]]
    others = others_in(output, [*read, *written], recursive=args.recursive)
    if others:
        print(said_others(others, output), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
