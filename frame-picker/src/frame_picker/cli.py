"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .images import SORTS
from .metrics import HASH_BITS
from .pick import PICKS, write_picks
from .unique import COMPARES, DEFAULT_SCENE_THRESHOLD, DEFAULT_THRESHOLD

PROGRESS_INTERVAL_S = 0.25

# Above this share of the input surviving, grouping is not really doing
# anything and the threshold is probably too low to be worth the wait.
BUSY_RATIO = 0.9


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pick-frames",
        description="Thin a folder of frames down to the ones worth keeping.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples
  pick-frames frames/capture --unique
  pick-frames frames/capture --unique --pick sharpest
  pick-frames frames/capture --unique -t 2 --dry-run
  pick-frames frames/capture --scenes --max 16 -o out/contact
  pick-frames frames/capture --every 5
  pick-frames frames/capture --ui

how it picks
  Frames run through a fixed pipeline, and every stage is off by default:

    collect -> --every -> --min-sharpness -> group -> --pick -> --max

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

picking by hand
  --ui looks at the folder with your eyes instead of the pipeline: it serves
  a page on 127.0.0.1 showing every frame, the runs they fall into, and the
  frame each run would give up, and Save writes whatever you clicked with the
  same manifest the pipeline would. The grouping flags set the page's opening
  suggestions; from there the knobs live in the page.
""",
    )
    parser.add_argument("input", type=Path, help="folder of frames")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output directory (default: picked/<folder name>/)",
    )
    parser.add_argument(
        "-r", "--recursive", action="store_true", help="also pick from subfolders"
    )
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order (default: natural)",
    )
    parser.add_argument(
        "--every", type=int, metavar="N", help="consider only every Nth frame"
    )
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
    parser.add_argument(
        "--scenes", action="store_true", help="end a run on a scene cut"
    )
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
        default="first",
        help="which frame of a run to keep (default: first)",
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
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would be picked without writing anything",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into the output directory even if it is not empty",
    )
    parser.add_argument(
        "--ui",
        action="store_true",
        help="pick by hand in the browser instead of running the pipeline",
    )
    parser.add_argument(
        "--port",
        type=int,
        metavar="N",
        default=0,
        help="port to serve --ui on (default: a free one)",
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="do not open a browser for --ui"
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress output"
    )
    return parser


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

    # A bare -t or --scene-threshold reads as "group this hard", so turn the
    # stage it belongs to on rather than quietly ignoring the number.
    unique = args.unique or args.threshold is not None
    scenes = args.scenes or args.scene_threshold is not None
    threshold = DEFAULT_THRESHOLD if args.threshold is None else args.threshold
    scene_threshold = (
        DEFAULT_SCENE_THRESHOLD
        if args.scene_threshold is None
        else args.scene_threshold
    )

    # The page is the pipeline's opposite: flags that only make sense when
    # nobody is looking are refused rather than ignored, and the ones that
    # only make sense with it are too.
    if args.ui and (args.dry_run or args.quiet):
        print("error: --dry-run and -q do not apply to --ui", file=sys.stderr)
        return 2
    if args.ui and (
        args.every is not None
        or args.max_frames is not None
        or args.min_sharpness is not None
    ):
        print(
            "error: --every, --max and --min-sharpness do not apply to --ui",
            file=sys.stderr,
        )
        return 2
    if not args.ui and (args.port or args.no_browser):
        print(
            "error: --port and --no-browser are only useful with --ui", file=sys.stderr
        )
        return 2
    if not 0 <= args.port <= 65535:
        print("error: --port must be between 0 and 65535", file=sys.stderr)
        return 2

    if not args.input.is_dir():
        print(f"error: no such directory: {args.input}", file=sys.stderr)
        return 2
    if not 0 <= threshold <= HASH_BITS:
        print(f"error: --threshold must be between 0 and {HASH_BITS}", file=sys.stderr)
        return 2
    if not 0.0 <= scene_threshold <= 1.0:
        print("error: --scene-threshold must be between 0 and 1", file=sys.stderr)
        return 2
    if args.every is not None and args.every < 1:
        print("error: --every must be 1 or more", file=sys.stderr)
        return 2
    if args.max_frames is not None and args.max_frames < 1:
        print("error: --max must be 1 or more", file=sys.stderr)
        return 2
    if args.min_sharpness is not None and args.min_sharpness < 0:
        print("error: --min-sharpness must not be negative", file=sys.stderr)
        return 2

    output = args.output or Path("picked") / args.input.resolve().name
    if (
        not args.dry_run
        and not args.force
        and output.is_dir()
        and any(output.iterdir())
    ):
        print(
            f"error: {output} is not empty; pass --force to write into it anyway",
            file=sys.stderr,
        )
        return 2

    if args.ui:
        return _run_ui(
            args,
            output,
            unique=unique,
            scenes=scenes,
            threshold=threshold,
            scene_threshold=scene_threshold,
        )

    try:
        manifest = write_picks(
            args.input,
            output,
            dry_run=args.dry_run,
            recursive=args.recursive,
            sort=args.sort,
            every=args.every,
            unique=unique,
            threshold=threshold,
            compare=args.compare,
            scenes=scenes,
            scene_threshold=scene_threshold,
            pick=args.pick,
            min_sharpness=args.min_sharpness,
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
        _summarize(manifest, output, dry_run=args.dry_run, knob=knob)
    return 0


def _run_ui(
    args: argparse.Namespace,
    output: Path,
    *,
    unique: bool,
    scenes: bool,
    threshold: int,
    scene_threshold: float,
) -> int:
    """Serve the folder, report each save, and return when the page is done."""
    from .ui import PickerSession, serve_picker

    # With no grouping asked for at all, the page still opens with the default
    # grouping as its suggestions, or the one button worth pressing starts
    # from nothing. The flags a user did pass arrive untouched.
    if not unique and not scenes:
        unique = True

    def report(manifest: dict, out: Path) -> None:
        knob = "-t" if unique else "--scene-threshold" if scenes else None
        _summarize(manifest, out, dry_run=False, knob=knob)

    try:
        session = PickerSession(
            args.input,
            recursive=args.recursive,
            sort=args.sort,
            unique=unique,
            threshold=threshold,
            compare=args.compare,
            scenes=scenes,
            scene_threshold=scene_threshold,
            pick=args.pick,
            on_progress=_make_progress(args.quiet),
        )
    except Exception as exc:  # noqa: BLE001 - surface any read failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    try:
        serve_picker(
            session,
            output,
            force=args.force,
            port=args.port,
            open_browser=not args.no_browser,
            on_save=report,
        )
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _summarize(
    manifest: dict, output: Path, *, dry_run: bool, knob: str | None
) -> None:
    picked = manifest["frames_picked"]
    found = manifest["source"]["frames_found"]
    of_total = f" of {found}" if found else ""
    print(f"\r{picked}{of_total} frames", file=sys.stderr)

    _advise(manifest, knob)

    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        print(f"written to {output}", file=sys.stderr)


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
            f"note: almost nothing was grouped away; "
            f"raise {knob} to collapse more of it",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
