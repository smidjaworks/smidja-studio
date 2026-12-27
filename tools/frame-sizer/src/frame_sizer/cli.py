"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .crop import DEFAULT_ROOM, CropSettings, crop_settings
from .earlier import others_in, refuse_other_manifest, said_others, said_taken_out
from .folder import ANCHORS_FILE, refuse_own_frames, size_folder, survey_folder
from .images import SORTS
from .resize import ResizeSettings, resize_settings
from .size import DEFAULT_FLAG, NormaliseSettings, normalise_settings

PROGRESS_INTERVAL_S = 0.25

_EPILOG = """\
what it does
  With none of --normalise, --to and --crop it only looks: each frame's character
  height (the box of its alpha), how far it sits off the set's median, and
  which frames pass --flag percent. Nothing is written.

normalise
  --normalise rescales the frames that pass the flag to the set's one height
  (the median, --target N, or --reference FRAME's own height) and moves each
  so its feet (or centre, or top: --anchor) sit on the line the other frames
  share. Frames inside the band keep their pixels. --keep 4,9 leaves frames
  alone (a crouch is short on purpose), --rescale 2 rescales one inside the
  band, --grow lets the cell grow to hold the largest. Frame numbers count
  from 1.

resize
  --to 64x64 brings the whole set to one size: pixel art is snapped to its
  painted grid first (--resample snap), the set cropped to the box that holds
  every frame (--no-trim keeps the canvas), then fitted: pad, crop or stretch,
  at the centre or the feet. --to art stops after the snap and the crop: the
  art at its own size.

crop
  --crop X,Y,W,H cuts every frame to one box, in the frames' own pixels;
  --crop character finds it: the box holding every frame's character, with
  --room PX around it (default 4); --crop everything holds any pixel that is
  not clear, specks too. --after keep (the default) leaves the frames at the
  box's size, fit scales the box back to each frame's size, centre puts it
  unscaled in the middle of each frame's size.

cutouts
  The character is what the alpha keeps, so run remove-background first. A
  frame with no transparency measures as the whole frame; the command says so.

examples
  size-frames cutouts/run
  size-frames cutouts/run --normalise
  size-frames cutouts/run --normalise --anchor feet --keep 5 -o sized/run
  size-frames cutouts/run --normalise --reference 1
  size-frames cutouts/slime --to 32x32 --anchor feet
  size-frames cutouts/slime --to art
  size-frames cutouts/run --crop character --room 8
  size-frames cutouts/run --crop 20,4,88,120 --after fit --resample smooth
"""


class UsageError(ValueError):
    """A misuse the command refuses before it runs: `error: {message}`, exit 2."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="size-frames",
        description="Measure a folder of frames, and bring them to one height or one size.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    _add_input_arguments(parser)
    _add_mode_arguments(parser)
    _add_normalise_arguments(parser)
    _add_resize_arguments(parser)
    _add_crop_arguments(parser)
    _add_shared_flags(parser)
    return parser


def _add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input", type=Path, help="folder of frames (cutouts)")
    parser.add_argument(
        "-o", "--output", type=Path, help="output folder (default: sized/<folder name>)"
    )


def _add_mode_arguments(parser: argparse.ArgumentParser) -> None:
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--normalise", action="store_true", help="bring the frames to the set's one height"
    )
    mode.add_argument("--to", metavar="SIZE", help="bring the set to one size: WxH, or art")
    mode.add_argument(
        "--crop", metavar="BOX", help="cut every frame to one box: X,Y,W,H, character or everything"
    )
    parser.add_argument(
        "--anchor",
        help="the line frames keep: feet (default), centre or top; for --to: centre "
        "(default) or feet",
    )
    parser.add_argument(
        "--resample",
        help="nearest (normalise's and --crop's default) or smooth; for --to also snap "
        "(its default)",
    )


def _add_normalise_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--flag",
        type=int,
        default=DEFAULT_FLAG,
        metavar="PCT",
        help=f"percent off the target that counts as off (default: {DEFAULT_FLAG})",
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--target", type=int, metavar="PX", help="the height to bring frames to")
    target.add_argument(
        "--reference", type=int, metavar="FRAME", help="this frame's own height is the target"
    )
    parser.add_argument("--keep", metavar="FRAMES", help="frames left alone, as 4,9")
    parser.add_argument("--rescale", metavar="FRAMES", help="frames rescaled though in the band")
    parser.add_argument(
        "--grow", action="store_true", help="the cell grows to hold the largest frame"
    )


def _add_resize_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--fit",
        choices=("pad", "crop", "stretch"),
        help="how the set meets --to's size (default: pad)",
    )
    parser.add_argument(
        "--no-trim",
        dest="trim",
        action="store_false",
        help="keep the canvas instead of cropping to the sprite",
    )


def _add_crop_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--after",
        choices=("keep", "fit", "centre"),
        help="what --crop's frames become: the box's size (keep, the default), the box scaled "
        "back to the frame's size (fit), or centred in it (centre)",
    )
    parser.add_argument(
        "--room",
        type=int,
        metavar="PX",
        help=f"margin around the box --crop finds (default: {DEFAULT_ROOM})",
    )


def _add_shared_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--sort",
        choices=SORTS,
        default="natural",
        help="frame order: natural (frame_9 before frame_10), name, mtime, none",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="report what would change without writing"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="write into a non-empty folder, replacing the frames an earlier run left there",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="suppress progress and the summary"
    )


def parse_frames(value: str | None, flag: str) -> list[int]:
    """``4,9`` as frame positions from 0, the user's numbers counting from 1."""
    if not value:
        return []
    try:
        numbers = [int(part) for part in value.split(",") if part.strip()]
    except ValueError:
        raise UsageError(f"{flag} takes frame numbers like 4,9, not {value!r}") from None
    if any(n < 1 for n in numbers):
        raise UsageError(f"{flag} counts frames from 1")
    return [n - 1 for n in numbers]


def parse_size(value: str) -> dict:
    """``--to``: ``WxH`` (or one side for a square), or ``art``."""
    if value.strip().lower() == "art":
        return {"art": True}
    width, by, height = value.strip().lower().partition("x")
    if not width.isdigit() or (by and not height.isdigit()):
        raise UsageError(f"--to takes a size like 64x64, or art, not {value!r}")
    return {"width": int(width), "height": int(height or width)}


def parse_box(value: str) -> dict:
    """``--crop``: ``X,Y,W,H`` as a box, or ``character`` / ``everything`` to find one."""
    word = value.strip().lower()
    if word in ("character", "everything"):
        return {"box": None, "find": word}
    parts = [part.strip() for part in word.split(",")]
    if len(parts) != 4 or not all(part.isdigit() for part in parts):
        raise UsageError(
            f"--crop takes a box like 20,4,88,120, or character or everything, not {value!r}"
        )
    return {"box": [int(part) for part in parts]}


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
        print(f"\r  read {loaded}/{total}", end="", file=sys.stderr)

    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        normalise, resize, crop = _prepare(args)
        output = args.output or Path("sized") / args.input.resolve().name
        if normalise or resize or crop:
            refuse_own_frames(args.input, output)
            refuse_other_manifest(output)
            _refuse_dirty_dir(output, dry_run=args.dry_run, force=args.force)
    except ValueError as exc:  # UsageError and the settings' SizeError are both one
        print(f"error: {exc}", file=sys.stderr)
        return 2

    progress = _make_progress(args.quiet)
    gone: list[int] = []
    try:
        if not (normalise or resize or crop):
            found = survey_folder(
                args.input, flag=args.flag, target=args.target, sort=args.sort, on_progress=progress
            )
            _print_survey(found, quiet=args.quiet)
            return 0
        manifest = size_folder(
            args.input,
            output,
            normalise=normalise,
            resize=resize,
            crop=crop,
            sort=args.sort,
            dry_run=args.dry_run,
            replace=args.force,
            on_replaced=gone.append,
            on_progress=progress,
        )
    except ValueError as exc:
        print(f"\rerror: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - surface any failure plainly
        print(f"\rerror: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        _summarize(manifest, output, dry_run=args.dry_run, gone=sum(gone))
    return 0


Prepared = tuple[NormaliseSettings | None, ResizeSettings | None, CropSettings | None]


def _prepare(args: argparse.Namespace) -> Prepared:
    """The checked settings for the mode asked for: (None, None, None) is a survey."""
    _require_directory(args.input, "folder")
    if args.crop is None:
        for flag, given in (("--after", args.after), ("--room", args.room)):
            if given is not None:
                raise UsageError(f"{flag} is for --crop")
    if args.normalise:
        return _normalise_of(args), None, None
    if args.to:
        return None, _resize_of(args), None
    if args.crop is not None:
        return None, None, _crop_of(args)
    for flag, given in (
        ("--keep", args.keep is not None),
        ("--rescale", args.rescale is not None),
        ("--reference", args.reference is not None),
        ("--anchor", args.anchor is not None),
        ("--resample", args.resample is not None),
        ("--grow", args.grow),
        ("--fit", args.fit is not None),
        ("--no-trim", not args.trim),
    ):
        if given:
            raise UsageError(f"{flag} needs --normalise or --to")
    return None, None, None


def _normalise_of(args: argparse.Namespace) -> NormaliseSettings:
    if args.fit is not None or not args.trim:
        raise UsageError("--fit and --no-trim are for --to, not --normalise")
    if args.reference is not None and args.reference < 1:
        raise UsageError("--reference counts frames from 1")
    knobs = {
        "target": args.target,
        "reference": None if args.reference is None else args.reference - 1,
        "anchor": args.anchor,
        "flag": args.flag,
        "resample": args.resample,
        "grow": args.grow,
        "keep": parse_frames(args.keep, "--keep"),
        "force": parse_frames(args.rescale, "--rescale"),
    }
    settings = normalise_settings(knobs)
    assert settings is not None  # the knobs are never empty
    return settings


def _resize_of(args: argparse.Namespace) -> ResizeSettings:
    for flag, given in (
        ("--target", args.target),
        ("--reference", args.reference),
        ("--keep", args.keep),
        ("--rescale", args.rescale),
    ):
        if given is not None:
            raise UsageError(f"{flag} is for --normalise, not --to")
    if args.grow:
        raise UsageError("--grow is for --normalise, not --to")
    knobs = {
        **parse_size(args.to),
        "fit": args.fit,
        "anchor": args.anchor,
        "resample": args.resample,
        "trim": args.trim,
    }
    settings = resize_settings(knobs)
    assert settings is not None
    return settings


def _crop_of(args: argparse.Namespace) -> CropSettings:
    for flag, given in (
        ("--target", args.target is not None),
        ("--reference", args.reference is not None),
        ("--keep", args.keep is not None),
        ("--rescale", args.rescale is not None),
        ("--anchor", args.anchor is not None),
        ("--grow", args.grow),
        ("--fit", args.fit is not None),
        ("--no-trim", not args.trim),
    ):
        if given:
            raise UsageError(f"{flag} is not for --crop")
    knobs = parse_box(args.crop)
    if knobs["box"] is not None and args.room is not None:
        raise UsageError("--room is for a box --crop finds, not one it is given")
    room = DEFAULT_ROOM if args.room is None else args.room
    settings = crop_settings(
        {**knobs, "after": args.after, "resample": args.resample, "room": room}
    )
    assert settings is not None
    return settings


def _require_directory(path: Path, what: str = "directory") -> None:
    if not path.is_dir():
        raise UsageError(f"no such {what}: {path}")


def _refuse_dirty_dir(output: Path, *, dry_run: bool, force: bool) -> None:
    if not dry_run and not force and output.is_dir() and any(output.iterdir()):
        raise UsageError(
            f"{output} is not empty; pass --force to replace what the last run left there"
        )


def _print_survey(found: dict, *, quiet: bool) -> None:
    """The survey as a table on stdout, and what it means on stderr (the summary, left out when
    quiet: the table is the survey's output, as recolour's groups are)."""
    width = max([len(f["file"]) for f in found["frames"]] + [5])
    print(f"{'frame':<{width}}  height   drift")
    for frame in found["frames"]:
        off = "  off" if frame["off"] else ""
        print(f"{frame['file']:<{width}}  {frame['height']:>6}  {frame['drift']:>+6.1%}{off}")
    if quiet:
        return
    flagged = ", ".join(str(i + 1) for i in found["flagged"])
    count = len(found["frames"])
    print(
        f"median {found['median']}px, flag {found['flag']}%: "
        + (f"{len(found['flagged'])} of {count} frames off ({flagged})" if flagged else "none off"),
        file=sys.stderr,
    )
    _advise_uncut(found["uncut"])
    if found["flagged"]:
        flag = "" if found["flag"] == DEFAULT_FLAG else f" --flag {found['flag']}"
        print(
            "note: to bring them to the set's height, keeping the feet on one line:\n"
            f"        size-frames <folder> --normalise{flag}",
            file=sys.stderr,
        )


def _summarize(manifest: dict, output: Path, *, dry_run: bool, gone: int) -> None:
    count = manifest["source"]["count"]
    if "normalise" in manifest:
        info = manifest["normalise"]
        changed = sum(1 for s in info["scales"] if s is not None)
        size = "x".join(map(str, info["cell"]))
        print(
            f"\r{changed} of {count} frames rescaled to {info['median']}px tall, "
            f"on a {size} cell ({info['anchor']} line)",
            file=sys.stderr,
        )
    elif "crop" in manifest:
        info = manifest["crop"]
        x, y, w, h = info["box"]
        to = "x".join(map(str, info["to"]))
        after = {"keep": "", "fit": f", scaled back to {to}", "centre": f", centred in {to}"}
        print(
            f"\r{info['cropped']} of {count} frames cropped to {w}x{h} at {x},{y}"
            + after[info["after"]],
            file=sys.stderr,
        )
    else:
        info = manifest["resize"]
        art = f", art pixel {info['art_pixel']}" if info["art_pixel"] > 1 else ""
        to = "x".join(map(str, info["to"]))
        print(f"\r{count} frames resized to {to}{art}", file=sys.stderr)
    if info.get("note"):
        print(info["note"], file=sys.stderr)
    _advise_uncut(manifest["uncut"])
    if manifest["anchors_left"]:
        print(
            f"note: {ANCHORS_FILE} was left behind: the frames moved, so its marks would not fit",
            file=sys.stderr,
        )
    if gone:
        print(said_taken_out(gone, output, dry_run=dry_run), file=sys.stderr)
    print("dry run: nothing written" if dry_run else f"written to {output}", file=sys.stderr)
    if not dry_run:
        others = others_in(output, [output / file["file"] for file in manifest["files"]])
        if others:
            print(said_others(others, output), file=sys.stderr)


def _advise_uncut(uncut: list[str]) -> None:
    if uncut:
        print(
            f"note: {len(uncut)} frame(s) have no transparency, so the character is the whole\n"
            "      frame; cut them first:\n"
            "        remove-background <folder>",
            file=sys.stderr,
        )


if __name__ == "__main__":
    raise SystemExit(main())
