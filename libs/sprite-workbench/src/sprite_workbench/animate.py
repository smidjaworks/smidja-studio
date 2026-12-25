"""The animate stage: the timing worked out, and the frames played by the page.

Nothing is encoded just to show an animation — the page plays the frames it
already holds, at the durations animation-builder would store. The arithmetic
here mirrors ``write_animation``'s, so what the page previews is what the file
will do, hundredths-of-a-second rounding included.

An animation is made on a saved sheet (``SheetStage``): its frames are the
sheet's, cut out of it at their boxes, and saving one stores it in the sheet's
atlas by name, beside the sheet's other animations, where the engine exports
read it. Encoding a gif, apng or webp of one is a separate, optional preview.
``AnimateStage`` itself plays a folder of frames, which compose's drawn frames are.

An animation may be a **flip** of another (``flip_of``, ``flip``: ``h`` left-right or ``v``
up-down): ``run_left`` is ``run`` mirrored. It plays mirrored copies of its source's frames,
which are put on the sheet under the packed ones (``sprite_packer.mirror``), so every engine
gets plain frames; its order, timing and loop are its source's, made again whenever the source
is stored, renamed or the sheet packed again. A flip of a flip is refused; one whose source is
removed goes with it.

A **run** plays a stretch of the frames several times over, one pass after another
(``runs``: ``start``, ``end``, ``times``); engines get the passes written out, so the sheet does
not grow. One run may play **until the game says** (``times`` 0): Godot has no such thing inside
one animation, so it is stored as three, ``<name>_start``, ``<name>_loop`` (looping) and
``<name>_end``, each with ``part_of`` naming the animation, and the page lists them as one.
"""

from __future__ import annotations

import itertools
import math
import re
import threading
from collections.abc import Iterable
from io import BytesIO
from pathlib import Path
from typing import cast

from PIL import Image

from animation_builder import (
    find_images,
    parsing,
    quantize_gif,
    target_size,
    timing,
    write_animation,
)
from animation_builder.animate import (
    DEFAULT_COLORS,
    DEFAULT_QUALITY,
    FORMATS,
    WEBP_MAX_SIDE,
)
from animation_builder.frames import RESAMPLES
from animation_builder.parsing import ParseError
from animation_builder.seam import loop_seam, small
from animation_builder.sheet import cut_frames, read_atlas
from sprite_packer import set_animations
from sprite_packer.mirror import FLIPS, mirror_frames, packed_count
from workbench_fs import name_problem, same_name

from .knobs import whole
from .pack import parse_color
from .positions import at
from .refusals import Exists, Invalid, invalid_on
from .thumbs import THUMB_CACHE, THUMB_WIDTH, LockedLRU, frame_bytes, thumb_width, thumbnail

# The suffix each format writes, so a saved animation lands where the command
# line chain would have put it: anims/<name>.gif, .png or .webp.
SUFFIX = {"gif": ".gif", "apng": ".png", "webp": ".webp"}

# An animation's name is part of its preview file's: anims/<sheet>.<name>.gif.
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$")

# The knobs that say what an animation is, kept with it in the atlas so the page can open it
# again as it was set; the rest (format, size, colours) only shape a preview file.
TIMING_KNOBS = (
    "frames",
    "fps",
    "duration",
    "durations",
    "holds",
    "repeats",
    "runs",
    "loop",
    "reverse",
    "boomerang",
)


def clean_name(value: object) -> str:
    name = str(value or "").strip()
    if not _NAME.match(name) or name.endswith("."):
        raise Invalid(
            "animate.bad_name",
            "an animation's name is 1-64 letters, digits, spaces, '.', '-' or '_', "
            "starting with a letter or digit",
        )
    # What Windows takes for a device (nul, com1.x) is refused on every system too.
    if name_problem(name) is not None:
        raise Invalid(
            "animate.name_reserved",
            "animation name {name!r} is reserved; pick another",
            name=name,
        )
    return name


def _taken(name: str, names: Iterable[str], previous: str | None = None) -> str | None:
    """The name among ``names`` that ``name`` would be one file with (the same, or the same
    but for case: ``anims/<sheet>.Walk.gif`` and ``.walk.gif`` are one file on Windows), or
    None. ``previous`` is the animation being renamed, which may change its own case."""
    return next((held for held in names if held != previous and same_name(held, name)), None)


# animation-builder's own grammar for ``--resize``, holds, repeats and durations, and its timing,
# its complaint an ``Invalid``.
_said = invalid_on(ParseError)
parse_size = _said(parsing.parse_size)
parse_durations = _said(timing.parse_durations)
parse_hold = _said(timing.parse_hold)
parse_repeat = _said(timing.parse_repeat)
repeat_counts = _said(timing.repeat_counts)
frame_durations = _said(timing.frame_durations)


def _number(value: object) -> float | None:
    """A knob as a finite number, typed as one or as its words; None when it is not one."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _fps(value: object) -> float:
    fps = _number(value)
    if fps is None or fps <= 0 or not math.isfinite(1000 / fps):
        raise Invalid(
            "animate.fps_invalid", "fps must be a number above 0, not {value!r}", value=value
        )
    return fps


def _texts(value: object) -> list[str]:
    """``holds`` or ``repeats`` as their texts; one on its own (no list) is read as one of them."""
    if value in (None, "", []):
        return []
    listed = cast("list[object]", value) if isinstance(value, list) else [value]
    return [str(text) for text in listed]


def _rate(knobs: dict) -> tuple[float | None, int | None, list[int] | None]:
    """At most one of fps, duration or durations — the page sends the one set."""
    fps = knobs.get("fps")
    duration = knobs.get("duration")
    durations = knobs.get("durations")
    given = [value for value in (fps, duration, durations) if value not in (None, "")]
    if len(given) > 1:
        raise Invalid("animate.rate_twice", "set only one of fps, duration or durations")
    return (
        _fps(fps) if fps not in (None, "") else None,
        whole(_number(duration), "duration", minimum=1) if duration not in (None, "") else None,
        parse_durations(str(durations)) if durations else None,
    )


def _scale(knobs: dict) -> tuple[float | None, tuple[int, int] | None]:
    scale = knobs.get("scale")
    resize = knobs.get("resize")
    if scale not in (None, "") and resize not in (None, ""):
        raise Invalid("animate.scale_and_resize", "set either scale or resize, not both")
    if resize not in (None, ""):
        return None, parse_size(str(resize))
    if scale not in (None, ""):
        factor = _number(scale)
        if factor is None:
            raise Invalid(
                "animate.scale_not_number", "scale must be a number, not {value!r}", value=scale
            )
        if factor <= 0:
            raise Invalid("animate.scale_not_positive", "scale must be greater than 0")
        return factor, None
    return None, None


def animation_args(knobs: dict) -> dict:
    """Turn the page's knobs into write_animation arguments, or raise why not.

    This is the single place the knobs are read; ``plan`` and ``save`` both
    go through it, so the two can never disagree about what was asked for.
    """
    fmt = str(knobs.get("format") or "gif")
    if fmt not in FORMATS:
        raise Invalid(
            "animate.format_unknown", "format must be one of {allowed}", allowed=", ".join(FORMATS)
        )

    fps, duration, durations = _rate(knobs)
    resample = str(knobs.get("resample") or "nearest")
    if resample not in RESAMPLES:
        raise Invalid(
            "animate.resample_unknown",
            "resample must be one of {allowed}",
            allowed=", ".join(RESAMPLES),
        )
    colors = whole(knobs.get("colors", DEFAULT_COLORS), "colors", minimum=2)
    if colors > 256:
        raise Invalid(
            "animate.colors_range", "colors must be between {low} and {high}", low=2, high=256
        )
    quality = whole(knobs.get("quality", DEFAULT_QUALITY), "quality", minimum=0)
    if quality > 100:
        raise Invalid(
            "animate.quality_range", "quality must be between {low} and {high}", low=0, high=100
        )

    scale, resize = _scale(knobs)
    return {
        "fmt": fmt,
        "fps": fps,
        "duration": duration,
        "durations": durations,
        "holds": [parse_hold(text) for text in _texts(knobs.get("holds"))],
        "repeats": [parse_repeat(text) for text in _texts(knobs.get("repeats"))],
        "loop": whole(knobs.get("loop", 0), "loop", minimum=0),
        "reverse": bool(knobs.get("reverse")),
        "boomerang": bool(knobs.get("boomerang")),
        "scale": scale,
        "resize": resize,
        "resample": resample,
        "background": parse_color(str(knobs.get("background") or "none")),
        "colors": colors,
        "dither": bool(knobs.get("dither", True)),
        "lossless": bool(knobs.get("lossless", True)),
        "quality": quality,
    }


RUN_MOST = 99


def parse_runs(value: object, count: int) -> list[dict]:
    """The page's ``runs``, checked and in order: ``{start, end, times}``, positions in the frames
    an animation is made of (``count`` of them, from 0); ``times`` 1 to 99, or 0 for until the game
    says, which one run at most may be."""
    if value in (None, "", []):
        return []
    if not isinstance(value, list):
        raise Invalid("animate.runs_not_list", "runs must be a list of start, end and times")
    runs = []
    for run in value:
        fields = (run.get(k) for k in ("start", "end", "times")) if isinstance(run, dict) else ()
        numbers = list(fields)
        if len(numbers) != 3 or any(
            not isinstance(n, int) or isinstance(n, bool) or n < 0 for n in numbers
        ):
            raise Invalid(
                "animate.bad_run", "a run is a start, an end and times, not {value!r}", value=run
            )
        start, end, times = numbers
        if times > RUN_MOST or end < start:
            raise Invalid(
                "animate.bad_run", "a run is a start, an end and times, not {value!r}", value=run
            )
        if end >= count:
            raise Invalid(
                "animate.run_outside",
                "the run {start}-{end} goes past the animation's {count} frames",
                start=start + 1,
                end=end + 1,
                count=count,
            )
        runs.append({"start": start, "end": end, "times": times})
    runs.sort(key=lambda r: r["start"])
    if any(a["end"] >= b["start"] for a, b in itertools.pairwise(runs)):
        raise Invalid("animate.runs_overlap", "two runs share a frame; runs may not overlap")
    if sum(1 for r in runs if r["times"] == 0) > 1:
        raise Invalid(
            "animate.two_untils", "only one run of an animation can play until the game says"
        )
    return runs


def played_runs(
    order: list[int], spans: list[int], counts: list[int], runs: list[dict]
) -> tuple[list[int], list[int], list, dict | None]:
    """``order`` and ``spans`` (frames already played their repeat ``counts``) with each run's
    passes written out: the order, the spans, each position's ``[run, pass]`` (or None) and, with a
    run until the game says, how many positions play before it, in it (once) and after it."""
    first = [sum(counts[:i]) for i in range(len(counts) + 1)]
    out, out_spans, passes = [], [], []
    parts = None
    at = 0
    for number, run in enumerate(runs):
        a, b = first[run["start"]], first[run["end"] + 1]
        out += order[at:a]
        out_spans += spans[at:a]
        passes += [None] * (a - at)
        if run["times"] == 0:
            parts = {"start": len(out), "loop": b - a}
        for n in range(run["times"] or 1):
            out += order[a:b]
            out_spans += spans[a:b]
            passes += [[number, n + 1]] * (b - a)
        at = b
    out += order[at:]
    out_spans += spans[at:]
    passes += [None] * (len(order) - at)
    if parts is not None:
        parts["end"] = len(out) - parts["start"] - parts["loop"]
    return out, out_spans, passes, parts


def reflipped(atlas_file: Path, animations: list[dict]) -> list[dict]:
    """``animations`` with every flip playing mirrored copies of its source's frames, at its
    source's timing; the copies are put on the sheet (and the ones no flip plays any more taken
    off). A flip whose source is gone, or is itself a flip, goes."""
    plain = {a["name"]: a for a in animations if not a.get("flip_of")}
    flips = [a for a in animations if a.get("flip_of") in plain]
    if not flips and "mirrored" not in read_atlas(atlas_file.with_suffix(".png")):
        return [a for a in animations if not a.get("flip_of")]
    wanted = {(i, flip["flip"]) for flip in flips for i in plain[flip["flip_of"]]["frames"]}
    copies = mirror_frames(atlas_file, wanted).get("mirrored", {})
    kept = []
    for animation in animations:
        source = plain.get(animation.get("flip_of"))
        if not animation.get("flip_of"):
            kept.append(animation)
        elif source is not None:
            kept.append(
                {
                    "name": animation["name"],
                    "flip_of": source["name"],
                    "flip": animation["flip"],
                    "frames": [copies[f"{i}~{animation['flip']}"] for i in source["frames"]],
                    "durations": list(source["durations"]),
                    "loop": source.get("loop", 0),
                }
            )
    return kept


def _parted(name: str, plan: dict, knobs: dict) -> list[dict]:
    """What the atlas keeps for ``plan`` stored as ``name``: one animation, or, with a run until the
    game says, its start (played once), its loop (looping, holding the knobs) and its end."""
    order, durations, parts = plan["order"], plan["durations"], plan.get("parts")
    if not parts:
        return [
            {
                "name": name,
                "frames": order,
                "durations": durations,
                "loop": plan["loop"],
                "knobs": knobs,
            }
        ]
    a = parts["start"]
    b = a + parts["loop"]
    items = []
    for part, lo, hi, loop in (("start", 0, a, 1), ("loop", a, b, 0), ("end", b, len(order), 1)):
        if hi > lo:
            item = {
                "name": f"{name}_{part}",
                "frames": order[lo:hi],
                "durations": durations[lo:hi],
                "loop": loop,
                "part_of": name,
                "part": part,
            }
            if part == "loop":
                item["knobs"] = knobs
            items.append(item)
    return items


class AnimateStage:
    """A folder of frames as animation-builder sees it, re-timed on demand."""

    def __init__(
        self,
        folder: str | Path,
        *,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
    ) -> None:
        self.folder = Path(folder)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.paths = find_images(folder, recursive=recursive, sort=sort)
        # Sizes come off the headers alone; pixels stay unread until a frame
        # is served or an animation saved.
        self.sizes: list[tuple[int, int]] = []
        for path in self.paths:
            with Image.open(path) as opened:
                self.sizes.append(opened.size)
        self._lock = threading.Lock()
        self._thumbs: LockedLRU[tuple[int, int], bytes] = LockedLRU(THUMB_CACHE)
        # The small copies the loop seam is measured on, one per frame, made once.
        self._small: dict[int, Image.Image] = {}

    @property
    def count(self) -> int:
        """How many frames the stage will play."""
        return len(self.paths)

    def _open(self, index: int) -> Image.Image:
        """One frame's picture, for a ``with`` block."""
        return Image.open(at(self.paths, index))

    def format_of(self, knobs: dict) -> str:
        """The validated format the knobs name, for naming the output file."""
        return animation_args(knobs)["fmt"]

    def frame_bytes(self, index: int) -> tuple[bytes, str]:
        """One frame for the page, re-encoded only if a browser cannot read it."""
        return frame_bytes(at(self.paths, index))

    def thumbnail(self, index: int, width: int = THUMB_WIDTH) -> bytes:
        """A JPEG thumbnail of one frame, cached by frame and width."""
        key = (index, thumb_width(width))
        cached = self._thumbs.get(key)
        if cached is not None:
            return cached
        at(self.paths, index)  # IndexError reaches the page as a 404
        with self._open(index) as opened:
            data = thumbnail(opened, width)
        self._thumbs.put(key, data)
        return data

    def small(self, index: int) -> Image.Image:
        """The copy of one frame the loop seam is measured on, cached."""
        with self._lock:
            cached = self._small.get(index)
        if cached is None:
            with self._open(index) as opened:
                cached = small(opened)
            with self._lock:
                self._small[index] = cached
        return cached

    def base(self, knobs: dict) -> list[int]:
        """The frames an animation is made of, before its timing: ``frames`` (indices, in the
        order they play) or every frame in order. Only the frames an animation is made of
        (``count``) count: a sheet's mirrored copies are its flips' own."""
        frames = knobs.get("frames")
        if frames in (None, "", []):
            return list(range(self.count))
        if not isinstance(frames, list):
            raise Invalid("animate.frames_not_list", "frames must be a list of frame numbers")
        for index in frames:
            if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < self.count:
                raise Invalid(
                    "animate.no_frame",
                    "there is no frame {frame!r}; there are {count}",
                    frame=index,
                    count=self.count,
                )
        return list(frames)

    def _size_out(
        self,
        base: list[int],
        fmt: str,
        *,
        scale: float | None,
        resize: tuple[int, int] | None,
    ) -> tuple[int, int]:
        """The size an animation of the frames ``base`` is written at, or why it cannot be."""
        sizes = {self.sizes[i] for i in base}
        if len(sizes) > 1 and resize is None:
            shapes = ", ".join(f"{w}x{h}" for w, h in sorted(sizes))
            raise Invalid(
                "animate.sizes_differ",
                "the frames are not all the same size ({sizes}); "
                "set a resize on the page to settle it",
                sizes=shapes,
            )
        size = target_size(self.sizes[base[0]], scale=scale, resize=resize)
        if fmt == "webp" and max(size) > WEBP_MAX_SIDE:
            raise Invalid(
                "animate.webp_too_large",
                "webp cannot store a side longer than {max}px, and this is {width}x{height}",
                max=WEBP_MAX_SIDE,
                width=size[0],
                height=size[1],
            )
        return size

    def plan(self, knobs: dict) -> dict:
        """What Save would write: the played order, the timings, the caveats."""
        args = animation_args(knobs)
        fmt = args["fmt"]
        base = self.base(knobs)

        size = self._size_out(base, fmt, scale=args["scale"], resize=args["resize"])

        # The same sequence write_animation puts the frames through: time the
        # originals, expand each frame to its repeat count, then reverse, then
        # append the boomerang's return leg. Holds and repeats count positions in
        # the base, which are the frames themselves when it is all of them.
        order = base
        spans = frame_durations(
            len(order),
            fps=args["fps"],
            duration=args["duration"],
            durations=args["durations"],
            holds=args["holds"],
        )
        counts = repeat_counts(len(order), args["repeats"])
        order = [index for index, times in zip(order, counts) for _ in range(times)]
        spans = [span for span, times in zip(spans, counts) for _ in range(times)]
        # Runs count positions in the base too, so a run of frames 3-6 takes their repeats along.
        runs = parse_runs(knobs.get("runs"), len(base))
        if any(r["times"] == 0 for r in runs) and (args["reverse"] or args["boomerang"]):
            raise Invalid(
                "animate.until_turns",
                "a run until the game says plays forwards; turn reverse and boomerang off",
            )
        order, spans, passes, parts = played_runs(order, spans, counts, runs)
        if args["reverse"]:
            order, spans, passes = order[::-1], spans[::-1], passes[::-1]
        if args["boomerang"] and len(order) >= 3:
            order = order + order[-2:0:-1]
            spans = spans + spans[-2:0:-1]
            passes = passes + passes[-2:0:-1]

        effective = quantize_gif(spans) if fmt == "gif" else list(spans)
        looped = order[parts["start"] : parts["start"] + parts["loop"]] if parts else order
        notes = []
        moved = sum(1 for asked, got in zip(spans, effective) if asked != got)
        if moved:
            notes.append(
                f"gif stores delays in hundredths of a second, so {moved} of "
                f"{len(spans)} frames will move and the animation runs "
                f"{sum(effective)}ms rather than {sum(spans)}ms. "
                f"webp keeps exact timing."
            )

        return {
            "folder": str(self.folder),
            "count": len(self.paths),
            "base": base,
            "played": len(order),
            "order": order,
            "durations": spans,
            "effective": effective,
            "format": fmt,
            "size": list(size),
            "loop": args["loop"],
            "total_ms": sum(effective),
            "notes": notes,
            # Whether the loop jumps where it starts again (animation_builder.seam): the loop
            # part's own ends when one plays until the game says.
            "seam": loop_seam([self.small(i) for i in looped], looped),
            "passes": passes,
            "parts": parts,
        }

    def save(self, knobs: dict, output: str | Path, *, force: bool | None = None) -> dict:
        """Encode and write the animation and its manifest, as build-animation
        would."""
        args = animation_args(knobs)
        output = Path(output)
        force = self.force if force is None else force
        if not force and output.exists():
            raise Exists(
                "save.exists",
                "{path} already exists; save with overwrite on to replace it",
                path=output,
            )
        return _said(write_animation)(
            self.folder,
            output,
            recursive=self.recursive,
            sort=self.sort,
            **args,
        )


class SheetStage(AnimateStage):
    """A saved sheet's frames, and the named animations its atlas carries.

    The frames are cut out of the sheet at their boxes and put back where they
    were drawn (``animation_builder.sheet``), so what plays here is what the
    game slices. An animation is stored in the atlas with its played frames,
    their milliseconds and its loop, plus the knobs it was timed with.
    """

    def __init__(self, sheet: str | Path, *, force: bool = False) -> None:
        self.sheet = Path(sheet)
        self.atlas_file = self.sheet.with_suffix(".json")
        self.folder = self.sheet
        self.recursive = False
        self.sort = "natural"
        self.force = force
        self._lock = threading.Lock()
        self._cut()

    def _picture(self) -> tuple[int, int] | None:
        """The sheet's picture's size and time on disk, or None when it is gone."""
        try:
            stat = self.sheet.stat()
        except OSError:
            return None
        return stat.st_size, stat.st_mtime_ns

    def is_current(self) -> bool:
        """Whether the frames were cut from the picture on disk now (not one written since)."""
        return self._picture() == self._stamp

    def _cut(self) -> None:
        """Cut the frames out of the sheet as it is now on disk."""
        self._stamp = self._picture()
        atlas = read_atlas(self.sheet)
        cut = cut_frames(self.sheet, atlas)
        self._images = [frame.image for frame in cut]
        self.paths = [frame.path for frame in cut]
        self.sizes = [image.size for image in self._images]
        self.packed = packed_count(atlas)
        self._thumbs: LockedLRU[tuple[int, int], bytes] = LockedLRU(THUMB_CACHE)
        self._small: dict[int, Image.Image] = {}

    @property
    def count(self) -> int:
        """The frames an animation is made of: the packed ones, not the mirrored copies the
        sheet carries for its flips."""
        return self.packed

    def _stored(self, animations: list[dict]) -> list[dict]:
        """Keep ``animations`` in the atlas, their flips played on fresh copies; the sheet's
        animations afterwards. The frames are cut again when the copies changed the sheet."""
        before = len(self.paths)
        had_copies = before != self.packed
        animations = reflipped(self.atlas_file, animations)
        stored = set_animations(self.atlas_file, animations)["animations"]
        if had_copies or len(read_atlas(self.sheet)["frames"]) != before:
            with self._lock:
                self._cut()
        return stored

    def _open(self, index: int) -> Image.Image:
        return at(self._images, index).copy()

    def frame_bytes(self, index: int) -> tuple[bytes, str]:
        buffer = BytesIO()
        at(self._images, index).save(buffer, "PNG")
        return buffer.getvalue(), ".png"

    @property
    def animations(self) -> list[dict]:
        """The atlas's animations as they are on disk now."""
        return read_atlas(self.sheet).get("animations") or []

    def store(self, name: str, knobs: dict, *, previous: str | None = None) -> list[dict]:
        """Keep the animation ``knobs`` make as ``name`` (in ``previous``'s place when it is
        renamed); the sheet's animations afterwards. The engine files the atlas lists follow."""
        name = clean_name(name)
        plan = self.plan(knobs)
        kept = {key: knobs[key] for key in TIMING_KNOBS if key in knobs}
        items = _parted(name, plan, kept)
        animations = self.animations
        names = {a["name"] for a in animations} | {
            a["part_of"] for a in animations if a.get("part_of")
        }
        clash = _taken(name, names, previous)
        if clash is not None:
            raise Invalid(
                "animate.name_taken",
                "the sheet already has an animation called {name!r}",
                name=clash,
            )
        place = previous if previous in names else name
        mine = [i for i, a in enumerate(animations) if place in (a["name"], a.get("part_of"))]
        others = [a for i, a in enumerate(animations) if i not in mine]
        taken = {a["name"] for a in others} | {a["part_of"] for a in others if a.get("part_of")}
        for item in items:
            clash = _taken(item["name"], taken)
            if clash is not None:
                raise Invalid(
                    "animate.name_taken",
                    "the sheet already has an animation called {name!r}",
                    name=clash,
                )
        if len(items) > 1 and any(a.get("flip_of") == place for a in others):
            raise Invalid(
                "animate.parts_flipped",
                "{name!r} has flips; remove them before a run of it plays until the game says",
                name=place,
            )
        at = mine[0] if mine else len(animations)
        animations = (
            [a for i, a in enumerate(animations) if i < at and i not in mine]
            + items
            + [a for i, a in enumerate(animations) if i >= at and i not in mine]
        )
        if previous and previous != name:
            # Its flips follow it under its new name.
            animations = [
                {**a, "flip_of": name} if a.get("flip_of") == previous else a for a in animations
            ]
        return self._stored(animations)

    def store_flip(
        self, name: str, of: str, flip: str = "h", *, previous: str | None = None
    ) -> list[dict]:
        """Keep ``name`` as ``of`` mirrored (``flip``: ``h`` or ``v``), in ``previous``'s place
        when it is renamed; the sheet's animations afterwards."""
        name = clean_name(name)
        animations = self.animations
        source = next((a for a in animations if a["name"] == of), None)
        parted = next((a for a in animations if of in (a["name"], a.get("part_of"))), None)
        if parted is not None and parted.get("part_of"):
            raise Invalid(
                "animate.flip_of_parts",
                "{name!r} plays until the game says, in parts; flip it in the game instead",
                name=parted["part_of"],
            )
        if source is None:
            raise Invalid(
                "animate.no_such_animation", "the sheet has no animation called {name!r}", name=of
            )
        if source.get("flip_of"):
            raise Invalid(
                "animate.flip_of_flip",
                "{name!r} is a flip itself; flip {source!r} instead",
                name=of,
                source=source["flip_of"],
            )
        if flip not in FLIPS:
            raise Invalid("animate.bad_flip", "flip is h (left-right) or v (up-down)")
        if name == of:
            raise Invalid("animate.flip_of_itself", "a flip needs a name of its own")
        names = [a["name"] for a in animations]
        parts_of = {a["part_of"] for a in animations if a.get("part_of")}
        clash = _taken(name, [*names, *parts_of], previous)
        if clash is not None:
            raise Invalid(
                "animate.name_taken",
                "the sheet already has an animation called {name!r}",
                name=clash,
            )
        item = {"name": name, "flip_of": of, "flip": flip, "frames": [], "durations": []}
        place = previous if previous in names else name
        if place in names:
            animations[names.index(place)] = item
        else:
            animations.append(item)
        return self._stored(animations)

    def order(self, names: list[str]) -> list[dict]:
        """Keep the sheet's animations in the order ``names`` gives, every one named once (one
        kept in parts by the animation they are of); the sheet's animations afterwards."""
        animations = self.animations
        rows = list(dict.fromkeys(a.get("part_of") or a["name"] for a in animations))
        if sorted(names) != sorted(rows):
            raise Invalid(
                "animate.order_mismatch",
                "the order must name each of the sheet's animations once: {names}",
                names=", ".join(rows),
            )
        place = {name: at for at, name in enumerate(names)}
        ordered = sorted(animations, key=lambda a: place[a.get("part_of") or a["name"]])
        return self._stored(ordered)

    def remove(self, name: str) -> list[dict]:
        """Take ``name`` off the sheet, and the flips of it with it."""
        animations = self.animations
        if name not in {a.get("part_of") or a["name"] for a in animations}:
            raise Invalid(
                "animate.no_such_animation", "the sheet has no animation called {name!r}", name=name
            )
        return self._stored([a for a in animations if name not in (a["name"], a.get("part_of"))])

    def save(self, knobs: dict, output: str | Path, *, force: bool | None = None) -> dict:
        """Encode the stored animation ``knobs`` name (``name``) as a preview file: its frames
        and timing come from the atlas, the format, size and colours from the knobs."""
        name = str(knobs.get("name") or "")
        if name not in [a["name"] for a in self.animations]:
            raise Invalid(
                "animate.unsaved",
                "save {name!r} on the sheet before writing a file of it",
                name=name,
            )
        args = animation_args(knobs)
        output = Path(output)
        force = self.force if force is None else force
        if not force and output.exists():
            raise Exists(
                "save.exists",
                "{path} already exists; save with overwrite on to replace it",
                path=output,
            )
        self._size_out(
            list(range(len(self.paths))),
            args["fmt"],
            scale=args["scale"],
            resize=args["resize"],
        )
        return write_animation(
            self.sheet,
            output,
            animation=name,
            fmt=args["fmt"],
            scale=args["scale"],
            resize=args["resize"],
            resample=args["resample"],
            background=args["background"],
            colors=args["colors"],
            dither=args["dither"],
            lossless=args["lossless"],
            quality=args["quality"],
        )
