"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .earlier import (
    others_in,
    refuse_other_manifest,
    refuse_source,
    said_others,
    said_taken_out,
)
from .images import SORTS, find_images
from .metrics import HASH_BITS
from .pick import DEFAULT_BLUR_MARGIN, PICKS, write_count, write_picks
from .unique import COMPARES, DEFAULT_SCENE_THRESHOLD, DEFAULT_THRESHOLD

PROGRESS_INTERVAL_S = 0.25

# Above this share of the input surviving, grouping is not really doing
# anything and the threshold is probably too low to be worth the wait.
BUSY_RATIO = 0.9

_EPILOG = """\
examples
  pick-frames frames/capture --unique
  pick-frames frames/capture --unique --pick sharpest
  pick-frames frames/capture --unique --skip-blur
  pick-frames frames/capture --unique -t 2 --dry-run
  pick-frames frames/capture --scenes --max 16 -o out/contact
  pick-frames frames/capture --every 5
  pick-frames frames/walk --count 8 --loop
  pick-frames frames/jump --count 6 --range 0-58

how it picks
  Frames run through a fixed pipeline, and every stage is off by default:

    collect -> --every -> --min-sharpness -> group -> --skip-blur -> --pick -> --max

  Grouping is the interesting part. Neighbouring frames that look like the
  same moment collapse into a run, and each run gives up exactly one frame.
  --unique groups by perceptual hash, --scenes groups by colour cut, and both
  together end a run on whichever notices first. With neither, nothing is
  grouped and every frame stands for itself.

thresholds
  -t is a distance between two 64-bit hashes, so 0 keeps only frames that are
  byte-identical in miniature and 64 would swallow the whole folder. 2 is
  strict, 5 is a good start, 10 is loose. Passing -t on its own turns --unique
  on, and --scene-threshold on its own turns --scenes on.

  --scene-threshold is 0..1 across the colour histogram. Cuts land above 0.25;
  lighting changes within a shot land well below it.

  --pick sharpest is what makes a run worth grouping: of six near-identical
  frames it hands back the one that is actually in focus rather than whichever
  came first.

blur
  A quick move smears the frames it passes through, and each of those differs
  most from the one before it, so each starts a run of its own and is kept.
  --skip-blur gives every frame a blur score, how little a second blur
  takes off its edges, which unlike sharpness does not grow with how much the
  picture holds. A frame scoring more than --blur-margin (default 0.03) above
  the crispest frame of its run is never kept; a frame alone in its run is
  measured against the nearest held pose on each side too, and a run that is
  all blur gives up nothing. Footage where every frame is a run of its own
  has no held pose, and keeps everything. Passing --blur-margin on its own
  turns --skip-blur on.

a set number of frames
  --count N asks the other way round: not what differs, but which N frames say
  the movement best. The clip is cut into N neighbouring parts and each gives
  up the frame that tells it best, so a held pose is one frame and an extreme
  keeps its own. Fewer come back when there are fewer poses to tell apart.
  --loop picks from one round of a movement that repeats and minds the step
  from the last frame to the first. --range A-B says which frames to pick from,
  by their position in the folder, both ends in it. --count replaces grouping,
  so --unique, --scenes, --pick, --skip-blur and --max do not go with it.

picking by hand
  The pipeline decides by arithmetic; a person with eyes on the frames
  decides better. sprite-workbench serves the same grouping as a page --
  thumbnails, the runs they fall into, the frame each run would give up --
  and Save writes whatever was clicked with the same manifest the pipeline
  would.
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pick-frames",
        description="Thin a folder of frames down to the ones worth keeping.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_pipeline_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="folder of frames")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output directory (default: picked/<folder name>/)",
    )
    parser.add_argument("--recursive", action="store_true", help="also pick from subfolders")
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order (default: natural)",
    )


def _add_pipeline_arguments(parser: argparse.ArgumentParser) -> None:
    """The stages of the pipeline, in the order frames pass through them."""
    parser.add_argument(
        "--count",
        type=int,
        metavar="N",
        help="pick the N frames that say the movement best, instead of grouping",
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="with --count: the movement repeats, pick from one round of it",
    )
    parser.add_argument(
        "--range",
        type=_frame_range,
        metavar="A-B",
        dest="stretch",
        help="with --count: pick from these frames only, counted from 0",
    )
    parser.add_argument("--every", type=int, metavar="N", help="consider only every Nth frame")
    parser.add_argument(
        "--unique",
        action="store_true",
        help="group near-duplicate frames and keep one of each",
    )
    parser.add_argument(
        "-t",
        "--threshold",
        type=int,
        metavar="N",
        help=f"hash distance that ends a run, 0-{HASH_BITS} "
        f"(default: {DEFAULT_THRESHOLD}); implies --unique",
    )
    parser.add_argument(
        "--compare",
        choices=COMPARES,
        default="last",
        help="what each frame is measured against (default: last)",
    )
    parser.add_argument("--scenes", action="store_true", help="end a run on a scene cut")
    parser.add_argument(
        "--scene-threshold",
        type=float,
        metavar="F",
        help=f"histogram distance that counts as a cut, 0-1 "
        f"(default: {DEFAULT_SCENE_THRESHOLD}); implies --scenes",
    )
    parser.add_argument(
        "--pick",
        choices=PICKS,
        help="which frame of a run to keep (default: first)",
    )
    parser.add_argument(
        "--skip-blur",
        action="store_true",
        help="never keep a frame blurrier than the frames near it",
    )
    parser.add_argument(
        "--blur-margin",
        type=float,
        metavar="F",
        help=f"how much blurrier than the crispest nearby frame is blurred, 0-1 "
        f"(default: {DEFAULT_BLUR_MARGIN}); implies --skip-blur",
    )
    parser.add_argument(
        "--min-sharpness",
        type=float,
        metavar="F",
        help="drop frames blurrier than this outright",
    )
    parser.add_argument(
        "--max",
        type=int,
        metavar="N",
        dest="max_frames",
        help="keep at most this many, spread evenly",
    )


def _frame_range(text: str) -> tuple[int, int]:
    first, dash, last = text.partition("-")
    if not (dash and first.isdecimal() and last.isdecimal() and int(first) <= int(last)):
        raise argparse.ArgumentTypeError(f"{text!r} is not a range of frames such as 12-40")
    return int(first), int(last)


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would be picked without writing anything",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into the output directory even if it is not empty, "
        "replacing the frames an earlier pick left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None

    last = 0.0

    def report(scanned: int, picked: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S:
            return
        last = now
        print(f"\r  scanned {scanned}, picked {picked}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        unique, scenes, threshold, scene_threshold, skip_blur, blur_margin = _prepare(args)
        output = args.output or Path("picked") / args.input.resolve().name
        refuse_source(args.input, output, find_images(args.input, recursive=args.recursive))
        refuse_other_manifest(output)
        _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gone: list[int] = []
    try:
        if args.count is not None:
            manifest = write_count(
                args.input,
                output,
                args.count,
                dry_run=args.dry_run,
                replace=args.force,
                on_replaced=gone.append,
                loop=args.loop,
                stretch=args.stretch,
                recursive=args.recursive,
                sort=args.sort,
                every=args.every,
                min_sharpness=args.min_sharpness,
                on_progress=_make_progress(args.quiet),
            )
        else:
            manifest = write_picks(
                args.input,
                output,
                dry_run=args.dry_run,
                replace=args.force,
                on_replaced=gone.append,
                recursive=args.recursive,
                sort=args.sort,
                every=args.every,
                unique=unique,
                threshold=threshold,
                compare=args.compare,
                scenes=scenes,
                scene_threshold=scene_threshold,
                pick=args.pick or "first",
                min_sharpness=args.min_sharpness,
                skip_blur=skip_blur,
                blur_margin=blur_margin,
                max_frames=args.max_frames,
                on_progress=_make_progress(args.quiet),
            )
    except Exception as exc:  # noqa: BLE001 - surface any read failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        # Whichever knob is on is the one worth naming in a hint. With both on,
        # -t is the one that does the fine work.
        knob = "-t" if unique else "--scene-threshold" if scenes else None
        _summarize(manifest, output, dry_run=args.dry_run, knob=knob, gone=sum(gone))
    return 0


def _prepare(args: argparse.Namespace) -> tuple[bool, bool, int, float, bool, float]:
    """Resolve the grouping stages the flags imply, and refuse bad values."""
    # A bare -t or --scene-threshold reads as "group this hard", so turn the
    # stage it belongs to on rather than quietly ignoring the number.
    unique = args.unique or args.threshold is not None
    scenes = args.scenes or args.scene_threshold is not None
    threshold = DEFAULT_THRESHOLD if args.threshold is None else args.threshold
    scene_threshold = (
        DEFAULT_SCENE_THRESHOLD if args.scene_threshold is None else args.scene_threshold
    )
    skip_blur = args.skip_blur or args.blur_margin is not None
    blur_margin = DEFAULT_BLUR_MARGIN if args.blur_margin is None else args.blur_margin

    _require_directory(args.input)
    _check_count(args, is_grouping=unique or scenes or skip_blur)
    if not 0 <= threshold <= HASH_BITS:
        raise UsageError(f"--threshold must be between 0 and {HASH_BITS}")
    if not 0.0 <= scene_threshold <= 1.0:
        raise UsageError("--scene-threshold must be between 0 and 1")
    if not 0.0 <= blur_margin <= 1.0:
        raise UsageError("--blur-margin must be between 0 and 1")
    if args.every is not None and args.every < 1:
        raise UsageError("--every must be 1 or more")
    if args.max_frames is not None and args.max_frames < 1:
        raise UsageError("--max must be 1 or more")
    if args.min_sharpness is not None and args.min_sharpness < 0:
        raise UsageError("--min-sharpness must not be negative")

    return unique, scenes, threshold, scene_threshold, skip_blur, blur_margin


def _check_count(args: argparse.Namespace, *, is_grouping: bool) -> None:
    """--count is a way of picking of its own: what it needs, and what does not go with it."""
    if args.count is None:
        if args.loop or args.stretch is not None:
            raise UsageError("--loop and --range go with --count")
        return
    if args.count < 1:
        raise UsageError("--count must be 1 or more")
    if is_grouping or args.pick is not None or args.max_frames is not None:
        raise UsageError(
            "--count does not go with --unique, --scenes, --pick, --skip-blur or --max"
        )


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


def _summarize(manifest: dict, output: Path, *, dry_run: bool, knob: str | None, gone: int) -> None:
    picked = manifest["frames_picked"]
    found = manifest["source"]["frames_found"]
    of_total = f" of {found}" if found else ""
    print(f"\r{picked}{of_total} frames", file=sys.stderr)

    _advise(manifest, knob)
    _say_count(manifest)

    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
        return
    print(f"written to {output}", file=sys.stderr)
    others = others_in(output, [output / frame["file"] for frame in manifest["frames"]])
    if others:
        print(said_others(others, output), file=sys.stderr)


def _say_count(manifest: dict) -> None:
    """What --count picked from, and why it may have picked fewer or found no round."""
    settings = manifest["settings"]
    if "count" not in settings:
        return
    first, last = settings["range"]
    if settings["range_from"] == "cycle":
        print(f"one round: frames {first}-{last}", file=sys.stderr)
    elif settings["loop"] and settings["range_from"] == "whole":
        print(
            "note: no round that repeats was found, so the whole folder was taken as one; "
            "say which frames are with --range",
            file=sys.stderr,
        )
    if manifest["frames_picked"] < settings["count"]:
        print("note: there are no more poses to tell apart than that", file=sys.stderr)


def _advise(manifest: dict, knob: str | None) -> None:
    """Say something when the result looks like the threshold is wrong."""
    scanned = manifest["frames_scanned"]
    if knob is None or scanned < 2:
        return

    picked = manifest["frames_picked"]

    if picked == 1:
        print(
            f"note: the whole folder collapsed into one frame; "
            f"lower {knob} to tell the frames apart",
            file=sys.stderr,
        )
    elif picked / scanned > BUSY_RATIO:
        print(
            f"note: almost nothing was grouped away; raise {knob} to collapse more of it",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
