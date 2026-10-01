"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from frame_extractor.extract import write_frames

from . import settings
from .chain import Workbench
from .server import VIDEO_SUFFIXES, serve_workbench

PROGRESS_INTERVAL_S = 0.25

# A grid of mismatched sizes pads every frame out to the largest one, which can
# leave most of the sheet empty. Say so, as pack-sprites does.
LOW_OCCUPANCY = 0.6
LOW_OCCUPANCY_MIN_SPRITES = 4

# A key that takes almost nothing, or almost everything, is nearly always the
# wrong key rather than an unusual picture -- remove-background's own view.
NOTHING_CLEARED = 0.001
EVERYTHING_CLEARED = 0.99

_EPILOG = """\
stages
  One page per stage, and the stages hand off to each other:

    pick     every frame a thumbnail, the runs they fall into, click what
             stays. Save writes picked/<name>/ plus its manifest, the same
             hand-picked files pick-frames reads.
    edit     the key of remove-background -- colour, tolerance, soft edge,
             despill -- applied frame by frame or to a batch, then the
             frame at its own pixels under an eraser, a restore brush, a
             colour brush and a magic eraser. Save writes cutouts/<name>/:
             keyed frames as the command writes them, hand work baked in.
    pack     the layout knobs of pack-sprites -- columns, padding, trim,
             grid or shelf -- with the sheet drawn for every setting.
    animate  the timing knobs of build-animation -- fps, holds, repeats,
             loop, boomerang -- played in the page before anything is
             encoded.

  Saving picks or cutouts re-aims the later stages at the new folder, so
  the chain moves forward without retyping a path. A picked or cutouts
  folder left by an earlier run counts too, so the workbench can be opened
  straight onto a folder the pipeline already thinned or keyed.

  Given a video instead of a folder, its frames are extracted first (the
  same engine extract-frames uses) and the chain opens on the result --
  video is stage zero, ahead of pick.

outputs
  Everything lands under one root, with the names the command line chain
  uses: <root>/picked/<name>/, <root>/cutouts/<name>/, <root>/sheets/<name>.png
  and <root>/anims/<name>.<gif|png|webp>, each with the manifest its tool
  writes. Running the commands themselves would produce the same files.

examples
  sprite-workbench frames/capture
  sprite-workbench frames/capture --stage animate
  sprite-workbench frames/capture -o out --port 31287 --no-browser
  sprite-workbench capture.mp4
  sprite-workbench capture.mp4 --start 12 --end 18 --max-frames 50
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sprite-workbench",
        description="Pick, edit, pack and animate a folder of frames from the browser.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_serving_arguments(parser)
    _add_chain_arguments(parser)
    _add_video_arguments(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        help=(
            "folder of frames, or a video to extract them from first "
            "(omit to open straight into the library)"
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help=(
            "folder the chain writes into (default: out/); for a video "
            "input, where the extracted frames land instead "
            "(default: <video folder>/frames/<video name>/)"
        ),
    )


def _add_serving_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--stage",
        choices=("pick", "edit", "pack", "animate"),
        default="pick",
        help="which page to open on (default: pick)",
    )
    parser.add_argument(
        "--port",
        type=int,
        metavar="N",
        default=0,
        help="port to serve on (default: a free one)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        default=None,
        help="do not open a browser (default: the open_browser setting, else yes)",
    )


def _add_chain_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-r", "--recursive", action="store_true", help="also read subfolders"
    )
    parser.add_argument(
        "--sort",
        # The same four orders every tool in the chain accepts.
        choices=("natural", "name", "mtime", "none"),
        default="natural",
        help="frame order (default: natural)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="let the stages write over earlier output (a video input's own, non-empty extraction folder too)",
    )


def _add_video_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--start",
        type=float,
        metavar="S",
        help="video input only: skip to this time, in seconds",
    )
    parser.add_argument(
        "--end",
        type=float,
        metavar="S",
        help="video input only: stop at this time, in seconds",
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        metavar="N",
        help="video input only: stop after extracting this many frames",
    )


def _make_progress():
    """A throttled one-line progress reporter on stderr."""
    if not sys.stderr.isatty():
        return None

    last = 0.0

    def report(scanned: int, picked: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S:
            return
        last = now
        print(f"\r  measured {scanned} frames, {picked} runs", end="", file=sys.stderr)

    return report


def _make_extract_progress():
    """A throttled one-line progress reporter for the extraction pass."""
    if not sys.stderr.isatty():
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

    is_video = _is_video(args.input)
    try:
        _validate(args, is_video)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    # A flag beats the settings, and the settings beat the built-in: the
    # command stays right even for a user whose workbench is configured
    # differently, without retyping what they have already chosen.
    saved = settings.load(settings.default_path())
    output_root = args.output or Path(saved["default_output_root"])

    folder = args.input
    if is_video:
        try:
            folder = _extract_video(args)
        except ValueError as exc:  # the non-empty folder it refuses to write into
            print(f"error: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:  # noqa: BLE001 - surface any decode failure plainly
            print(f"\rerror: {exc}", file=sys.stderr)
            return 1

    workbench = None
    if folder is not None:
        try:
            workbench = Workbench(
                folder,
                output_root=output_root,
                recursive=args.recursive,
                sort=args.sort,
                force=args.force,
                on_progress=_make_progress(),
            )
        except Exception as exc:  # noqa: BLE001 - surface any read failure plainly
            print(f"\rerror: {exc}", file=sys.stderr)
            return 1

    # An explicit --no-browser wins; without it the setting decides.
    open_browser = not args.no_browser if args.no_browser is not None else saved["open_browser"]
    try:
        serve_workbench(
            workbench,
            port=args.port,
            open_browser=open_browser,
            start_stage=args.stage,
            on_save=_report,
        )
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _is_video(path: Path | None) -> bool:
    return (
        path is not None
        and path.suffix.lower() in VIDEO_SUFFIXES
        and path.is_file()
    )


def _validate(args: argparse.Namespace, is_video: bool) -> None:
    # The one path check here is three-shaped -- a video suffix that is not a
    # file, a folder that is not there, no input at all -- so it stays inline
    # rather than taking the _require_directory shape the chain tools use.
    if args.input is not None and not is_video and not args.input.is_dir():
        if args.input.suffix.lower() in VIDEO_SUFFIXES:
            raise UsageError(f"no such file: {args.input}")
        raise UsageError(f"no such directory: {args.input}")
    if not 0 <= args.port <= 65535:
        raise UsageError("--port must be between 0 and 65535")
    if not is_video and (
        args.start is not None or args.end is not None or args.max_frames is not None
    ):
        raise UsageError("--start/--end/--max-frames require a video input")


def _refuse_dirty_dir(output: Path, *, force: bool) -> None:
    if not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to write into it anyway"
        )


def _extract_video(args: argparse.Namespace) -> Path:
    """Stage zero: pull the video's frames out and hand back the folder."""
    extract_dir = args.output or (args.input.parent / "frames" / args.input.stem)
    _refuse_dirty_dir(extract_dir, force=args.force)
    write_frames(
        args.input,
        extract_dir,
        start=args.start,
        end=args.end,
        max_frames=args.max_frames,
        on_progress=_make_extract_progress(),
    )
    return extract_dir


def _report(stage: str, manifest: dict, output: Path, extra: dict) -> None:
    """Say what each save wrote, in the words its own tool would use."""
    _REPORTERS[stage](manifest, output, extra)


def _report_pick(manifest: dict, output: Path, extra: dict) -> None:
    picked = manifest["frames_picked"]
    found = manifest["source"]["frames_found"]
    of_total = f" of {found}" if found else ""
    print(f"\r{picked}{of_total} frames", file=sys.stderr)
    print(f"written to {output}", file=sys.stderr)


def _report_edit(manifest: dict, output: Path, extra: dict) -> None:
    by_hand = f", {manifest['edited']} edited by hand" if manifest.get("edited") else ""
    print(
        f"\r{manifest['images']} images, {manifest['keyed']} keyed{by_hand}, "
        f"{manifest['cleared'] * 100:.0f}% cleared overall",
        file=sys.stderr,
    )
    print(f"written to {output}", file=sys.stderr)
    # The advice is about the key, so only keyed frames are consulted.
    shares = [c["cleared"] for c in manifest["cutouts"] if c["keyed"]]
    if shares and max(shares) < NOTHING_CLEARED:
        print(
            "\nnote: almost nothing matched. Check the colour, or raise "
            "tolerance if\n      the background is not perfectly flat.",
            file=sys.stderr,
        )
    elif shares and min(shares) > EVERYTHING_CLEARED:
        print(
            "\nnote: almost everything matched, so the subject went with the\n"
            "      background. Lower tolerance.",
            file=sys.stderr,
        )


def _report_pack(manifest: dict, output: Path, extra: dict) -> None:
    sheet = manifest["sheet"]
    count = manifest["source"]["count"]
    used = f"{manifest['occupancy'] * 100:.0f}% used"
    if sheet["layout"] == "grid":
        cell = sheet["cell"]
        shape = (
            f"grid, {sheet['columns']}x{sheet['rows']} of "
            f"{cell['width']}x{cell['height']} cells"
        )
    else:
        shape = "packed"
    print(
        f"\r{count} sprites packed into {sheet['width']}x{sheet['height']} "
        f"({shape}, {used})",
        file=sys.stderr,
    )
    print(f"written to {output} and {output.with_suffix('.json')}", file=sys.stderr)
    _report_library(extra)
    if (
        sheet["layout"] == "grid"
        and count >= LOW_OCCUPANCY_MIN_SPRITES
        and manifest["occupancy"] < LOW_OCCUPANCY
    ):
        print(
            "\nnote: most of this sheet is empty. A grid is sized by its cells, "
            "and\n      every frame claims a whole one whether it fills it or "
            "not. Packing by size\n      instead would use the space: try the "
            "packed layout, with trim on.",
            file=sys.stderr,
        )


def _report_animate(manifest: dict, output: Path, extra: dict) -> None:
    animation = manifest["animation"]
    repeat = "loops forever" if animation["loop"] == 0 else f"loops {animation['loop']}x"
    print(
        f"\r{animation['frames']} frames, {animation['duration_ms']}ms, "
        f"{animation['format']} {animation['width']}x{animation['height']}, {repeat}",
        file=sys.stderr,
    )
    print(
        f"written to {output} and {output.with_suffix('.json')}",
        file=sys.stderr,
    )
    _report_library(extra)
    rounded = sum(1 for f in manifest["frames"] if f["duration_ms"] != f["effective_ms"])
    if rounded:
        asked = sum(f["duration_ms"] for f in manifest["frames"])
        print(
            f"\nnote: gif stores delays in hundredths of a second, so {rounded} of "
            f"{len(manifest['frames'])} frames moved and\n      the animation runs "
            f"{animation['duration_ms']}ms rather than {asked}ms. For exact timing:\n"
            f"        build-animation <folder> --format webp",
            file=sys.stderr,
        )


_REPORTERS = {
    "pick": _report_pick,
    "edit": _report_edit,
    "pack": _report_pack,
    "animate": _report_animate,
}


def _report_library(extra: dict) -> None:
    """Say what the library made of a pack or animate save, if anything."""
    if extra.get("library_copy"):
        print(f"copied to {extra['library_copy']}", file=sys.stderr)
    elif extra.get("note"):
        print(f"\nnote: {extra['note']}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
