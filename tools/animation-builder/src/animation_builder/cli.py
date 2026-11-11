"""Command line entry point."""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

from PIL import ImageColor

from .animate import (
    DEFAULT_COLORS,
    DEFAULT_QUALITY,
    DEFAULT_SUFFIX,
    FORMATS,
    write_animation,
)
from .frames import RESAMPLES
from .images import SORTS
from .sheet import atlas_path, is_sheet
from .timing import DEFAULT_FPS, parse_durations, parse_hold, parse_repeat

PROGRESS_INTERVAL_S = 0.25

# A handful of frames gone by in a quarter of a second reads as a flicker
# rather than as an animation. Say so rather than let the user ship it.
BRIEF_MS = 400
BRIEF_FRAMES = 6

_EPILOG = """\
timing
  Every frame lasts 1000/--fps milliseconds unless told otherwise. --duration
  sets the same span in milliseconds instead, and --durations spells the whole
  sequence out: 100x3,500,100x2 is six frames, the fourth one held. The list
  must match the frame count or divide evenly into it.

  --hold overrides single frames afterwards, and repeats: --hold last=500,
  --hold 3=200, --hold 4-7=200. Use last rather than -1, which argparse reads
  as a flag.

  --repeat plays a frame more than once, and repeats: --repeat 3=2, --repeat
  4-7=2, --repeat last=3. The count is total plays, so 3=2 puts frame 3 in
  the sequence twice, each copy at the duration the timing knobs gave it.

formats
  gif   256 colours and one-bit transparency, and delays in hundredths of a
        second, so durations are rounded and the summary says by how much. One
        palette is shared across every frame, or the colours shimmer.
  apng  full alpha, full colour, millisecond delays. Written as .png.
  webp  full alpha, millisecond delays, lossless unless --lossy. Lossless
        suits sprites and is enormous for anything photographic; --lossy is
        a fraction of the size of the same animation as a gif.

sheets
  The input may be a sheet pack-sprites wrote, with its atlas (<sheet>.json)
  beside it. Its frames are cut out and put back where they were drawn, so a
  trimmed sheet plays without jumping. --animation NAME plays one of the
  animations the atlas names, as it is timed there; the timing flags are
  refused beside it, --reverse and --boomerang are not.

examples
  build-animation frames/run
  build-animation sheets/fox.png --animation run --format webp
  build-animation frames/run --fps 8 --hold last=400
  build-animation picked/run --durations 60x4,300,60x2 --format webp
  build-animation cutouts --boomerang --scale 2 -o out/run.png
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build-animation",
        description="Build a GIF, APNG or animated WebP from a folder of frames.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_output_arguments(parser)
    _add_timing_arguments(parser)
    _add_size_arguments(parser)
    _add_encoding_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "input", type=Path, help="folder of frames, or a packed sheet with its atlas beside it"
    )
    parser.add_argument(
        "--animation",
        help="play this one of the sheet's named animations: its frames, timing and loop",
    )


def _add_output_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output animation (default: anims/<folder name>.gif)",
    )
    parser.add_argument(
        "--format",
        dest="fmt",
        choices=FORMATS,
        help="gif, apng or webp (default: from the output suffix)",
    )


def _add_timing_arguments(parser: argparse.ArgumentParser) -> None:
    # All three answer the same question, so argparse refuses the combination
    # rather than the tool quietly picking a winner.
    rate = parser.add_mutually_exclusive_group()
    rate.add_argument(
        "--fps",
        type=float,
        help=f"frames per second (default: {DEFAULT_FPS:g})",
    )
    rate.add_argument("-d", "--duration", type=int, help="milliseconds per frame, every frame")
    rate.add_argument(
        "--durations",
        help="milliseconds per frame, spelled out: 100x3,500,100x2",
    )
    parser.add_argument(
        "--hold",
        dest="holds",
        action="append",
        default=[],
        metavar="TARGET=MS",
        help="hold some frames longer: 3=200, 4-7=200, first=200, last=200",
    )
    parser.add_argument(
        "--repeat",
        dest="repeats",
        action="append",
        default=[],
        metavar="TARGET=N",
        help="play some frames more than once: 3=2, 4-7=2, first=2, last=3",
    )
    parser.add_argument(
        "--loop",
        type=int,
        default=0,
        help="times to play, 0 for forever (default: 0)",
    )
    parser.add_argument("--reverse", action="store_true", help="play the frames backwards")
    parser.add_argument(
        "--boomerang",
        action="store_true",
        help="append the return leg for a ping-pong loop",
    )


def _add_size_arguments(parser: argparse.ArgumentParser) -> None:
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--scale", type=float, help="resize by a factor, e.g. 0.5")
    size.add_argument("--resize", help="resize to an exact size, as WxH")
    parser.add_argument(
        "--resample",
        choices=RESAMPLES,
        default="nearest",
        help="resampling filter, nearest keeps pixel art crisp (default: nearest)",
    )


def _add_encoding_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--background",
        default="none",
        help="fill colour: none (default), #rrggbb[aa], a colour name, or r,g,b[,a]",
    )
    parser.add_argument(
        "--colors",
        type=int,
        default=DEFAULT_COLORS,
        help=f"gif palette size, 2 to 256 (default: {DEFAULT_COLORS})",
    )
    parser.add_argument(
        "--no-dither",
        dest="dither",
        action="store_false",
        help="gif: flat bands of colour instead of dithering",
    )
    parser.add_argument(
        "--lossy",
        dest="lossless",
        action="store_false",
        help="webp: compress lossily, at --quality",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=DEFAULT_QUALITY,
        help=f"webp quality when --lossy, 0 to 100 (default: {DEFAULT_QUALITY})",
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order: natural (frame_9 before frame_10), name, mtime, none",
    )
    parser.add_argument(
        "--recursive", action="store_true", help="also animate frames in subfolders"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report the animation it would produce without writing anything",
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing animation")
    parser.add_argument("-q", "--quiet", action="store_true", help="suppress progress output")


_SIZE = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)


def parse_size(value: str) -> tuple[int, int]:
    match = _SIZE.match(value.strip())
    if not match:
        raise ValueError(f"resize must look like 128x128, not {value!r}")
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise ValueError("resize must be at least 1x1")
    return width, height


def parse_color(value: str) -> tuple[int, int, int, int] | None:
    """Parse a background colour, or None for transparent."""
    value = value.strip()
    if value.lower() in ("none", "transparent"):
        return None

    if "," in value:
        try:
            parts = [int(p) for p in value.split(",")]
        except ValueError:
            raise ValueError(f"not a colour: {value!r}") from None
        if len(parts) == 3:
            parts.append(255)
        if len(parts) != 4 or not all(0 <= p <= 255 for p in parts):
            raise ValueError(f"not a colour: {value!r}")
        return tuple(parts)  # type: ignore[return-value]

    try:
        return ImageColor.getcolor(value, "RGBA")  # type: ignore[return-value]
    except ValueError:
        raise ValueError(f"not a colour: {value!r}") from None


def _make_progress(quiet: bool):
    """A throttled one-line progress reporter on stderr."""
    if quiet or not sys.stderr.isatty():
        return None

    last = 0.0

    def report(loaded: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last < PROGRESS_INTERVAL_S and loaded < total:
            return
        last = now
        print(f"\r  loaded {loaded}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        _validate(args)
        background = parse_color(args.background)
        resize = parse_size(args.resize) if args.resize else None
        durations = parse_durations(args.durations) if args.durations else None
        holds = [parse_hold(text) for text in args.holds]
        repeats = [parse_repeat(text) for text in args.repeats]
        output = _resolve_output(args)
        _refuse_existing(output, dry_run=args.dry_run, force=args.force)
        _refuse_sidecar(output, args.input, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError is one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        manifest = write_animation(
            args.input,
            output,
            fmt=args.fmt,
            fps=args.fps,
            duration=args.duration,
            durations=durations,
            holds=holds,
            repeats=repeats,
            loop=args.loop,
            reverse=args.reverse,
            boomerang=args.boomerang,
            scale=args.scale,
            resize=resize,
            resample=args.resample,
            background=background,
            colors=args.colors,
            dither=args.dither,
            lossless=args.lossless,
            quality=args.quality,
            recursive=args.recursive,
            sort=args.sort,
            dry_run=args.dry_run,
            on_progress=_make_progress(args.quiet),
            animation=args.animation,
        )
    except ValueError as exc:
        print(f"\rerror: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any build failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run)
    return 0


def _validate(args: argparse.Namespace) -> None:
    if is_sheet(args.input):
        timed = (
            args.fps is not None
            or args.duration is not None
            or args.durations
            or args.holds
            or args.repeats
        )
        if args.animation is not None and timed:
            raise UsageError(
                "--animation is timed by the sheet; drop --fps, --duration, --durations, --hold and --repeat"
            )
    else:
        if args.animation is not None:
            raise UsageError(
                "--animation names one of a sheet's animations; give the sheet, not a folder"
            )
        _require_directory(args.input, "folder or sheet")
    if args.loop < 0:
        raise UsageError("--loop must be >= 0")
    if not 2 <= args.colors <= 256:
        raise UsageError("--colors must be between 2 and 256")
    if not 0 <= args.quality <= 100:
        raise UsageError("--quality must be between 0 and 100")


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_existing(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.exists():
        raise UsageError(f"{output} already exists; pass --force to overwrite it")


def _refuse_sidecar(output: Path, source: Path, *, dry_run: bool, force: bool) -> None:
    """The manifest lands beside the animation as ``<name>.json``: never over the
    sheet's own atlas, and over another file only with --force."""
    sidecar = output.with_suffix(".json")
    if is_sheet(source) and sidecar.resolve() == atlas_path(source).resolve():
        raise UsageError(
            f"{sidecar} is the atlas of {source}, and the manifest would replace it; "
            "pick another --output"
        )
    _refuse_existing(sidecar, dry_run=dry_run, force=force)


def _resolve_output(args: argparse.Namespace) -> Path:
    if args.output is not None:
        return args.output
    suffix = DEFAULT_SUFFIX[args.fmt or "gif"]
    if is_sheet(args.input):
        stem = args.input.stem + (f".{args.animation}" if args.animation else "")
        return Path("anims") / f"{stem}{suffix}"
    return Path("anims") / f"{args.input.resolve().name}{suffix}"


def _summarize(manifest: dict, output: Path, *, dry_run: bool) -> None:
    animation = manifest["animation"]
    loop = animation["loop"]
    repeat = "loops forever" if loop == 0 else f"plays {loop}x"

    print(
        f"\r{animation['frames']} frames, {animation['duration_ms']}ms, "
        f"{animation['format']} {animation['width']}x{animation['height']}, {repeat}",
        file=sys.stderr,
    )

    if dry_run:
        print("dry run: nothing written", file=sys.stderr)
    else:
        sidecar = output.with_suffix(".json")
        print(f"written to {output} and {sidecar}", file=sys.stderr)

    _advise(manifest)


def _advise(manifest: dict) -> None:
    """Say something when the animation looks like it will disappoint."""
    animation = manifest["animation"]
    settings = manifest["settings"]
    frames = manifest["frames"]

    rounded = sum(1 for f in frames if f["duration_ms"] != f["effective_ms"])
    if rounded:
        asked = sum(f["duration_ms"] for f in frames)
        print(
            f"\nnote: gif stores delays in hundredths of a second, so "
            f"{rounded} of {len(frames)} frames moved and the\n"
            f"      animation runs {animation['duration_ms']}ms rather than "
            f"{asked}ms. For exact timing:\n"
            f"        build-animation <folder> --format webp",
            file=sys.stderr,
        )

    stored = animation["stored_frames"]
    if stored is not None and stored < animation["frames"]:
        print(
            f"\nnote: only {stored} of {animation['frames']} frames reached the "
            f"file. Frames identical to the one\n"
            f"      before them are merged by the encoder, and their time added "
            f"to it.",
            file=sys.stderr,
        )

    # A sheet's named animation is timed in its atlas, where the flags cannot reach.
    named = (manifest.get("sheet") or {}).get("animation")
    if animation["duration_ms"] < BRIEF_MS and animation["frames"] < BRIEF_FRAMES:
        how = (
            f"      Slow {named!r} down where it is timed, in the sheet's atlas."
            if named
            else "      Slow it down, or hold the last frame:\n"
            "        build-animation <folder> --fps 4 --hold last=500"
        )
        print(
            f"\nnote: the whole animation lasts {animation['duration_ms']}ms, "
            f"which reads as a flicker.\n{how}",
            file=sys.stderr,
        )

    seam = manifest.get("loop_seam")
    if seam and seam["jumps"]:
        names = {f["source_index"]: f["name"] for f in frames}
        where = "animation" if named else "folder"
        command = f"<sheet> --animation {named}" if named else "<folder>"
        print(
            f"\nnote: the loop jumps from {names.get(seam['from'])} back to "
            f"{names.get(seam['to'])} ({seam['difference']:.2f} against\n"
            f"      {seam['typical']:.2f} for a typical step). Leave the last frame "
            f"out of the {where} if it is\n"
            f"      a step too many, or play it there and back so it closes:\n"
            f"        build-animation {command} --boomerang",
            file=sys.stderr,
        )

    scale = settings["scale"]
    if scale is not None and scale < 1 and settings["resample"] == "nearest":
        print(
            "\nnote: nearest-neighbour scaling down drops whole rows and columns, "
            "which looks\n"
            "      ragged on anything but pixel art:\n"
            "        build-animation <folder> --scale "
            f"{scale:g} --resample lanczos",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
