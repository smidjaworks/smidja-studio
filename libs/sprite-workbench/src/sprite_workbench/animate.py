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
"""

from __future__ import annotations

import re
import threading
from collections import OrderedDict
from io import BytesIO
from pathlib import Path

from PIL import Image

from animation_builder import (
    find_images,
    frame_durations,
    parse_durations,
    parse_hold,
    parse_repeat,
    quantize_gif,
    repeat_counts,
    target_size,
    write_animation,
)
from animation_builder.animate import (
    DEFAULT_COLORS,
    DEFAULT_QUALITY,
    FORMATS,
    WEBP_MAX_SIDE,
)
from animation_builder.frames import RESAMPLES
from animation_builder.seam import loop_seam, small
from animation_builder.sheet import cut_frames, read_atlas
from sprite_packer import set_animations

from .pack import _whole, parse_color
from .positions import at
from .refusals import Exists, Invalid
from .thumbs import flatten_over_white, jpeg_thumbnail

# The suffix each format writes, so a saved animation lands where the command
# line chain would have put it: anims/<name>.gif, .png or .webp.
SUFFIX = {"gif": ".gif", "apng": ".png", "webp": ".webp"}

THUMB_WIDTH = 320
THUMB_CACHE = 512  # entries; a 320px JPEG is a few KB, so this is tens of MB

# What a browser can decode straight from the wire. The rest of the image
# suffixes count as frames but not as anything the page can play, so those
# are re-encoded as PNG before they reach it.
BROWSER_TYPES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"})

_SIZE = re.compile(r"^(\d+)x(\d+)$", re.IGNORECASE)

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
    return name


def parse_size(value: str) -> tuple[int, int]:
    """Read a ``128x128`` resize. The grammar animation-builder's cli accepts."""
    match = _SIZE.match(value.strip())
    if not match:
        raise Invalid(
            "animate.resize_malformed", "resize must look like 128x128, not {value!r}", value=value
        )
    width, height = int(match.group(1)), int(match.group(2))
    if width < 1 or height < 1:
        raise Invalid("animate.resize_too_small", "resize must be at least 1x1")
    return width, height


def _rate(knobs: dict) -> tuple[float | None, int | None, list[int] | None]:
    """At most one of fps, duration or durations — the page sends the one set."""
    fps = knobs.get("fps")
    duration = knobs.get("duration")
    durations = knobs.get("durations")
    given = [value for value in (fps, duration, durations) if value not in (None, "")]
    if len(given) > 1:
        raise Invalid("animate.rate_twice", "set only one of fps, duration or durations")
    return (
        float(fps) if fps not in (None, "") else None,
        int(duration) if duration not in (None, "") else None,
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
        try:
            factor = float(scale)
        except ValueError:
            raise Invalid(
                "animate.scale_not_number", "scale must be a number, not {value!r}", value=scale
            ) from None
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
    colors = _whole(knobs.get("colors", DEFAULT_COLORS), "colors", minimum=2)
    if colors > 256:
        raise Invalid(
            "animate.colors_range", "colors must be between {low} and {high}", low=2, high=256
        )
    quality = _whole(knobs.get("quality", DEFAULT_QUALITY), "quality", minimum=0)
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
        "holds": [parse_hold(str(text)) for text in knobs.get("holds") or []],
        "repeats": [parse_repeat(str(text)) for text in knobs.get("repeats") or []],
        "loop": _whole(knobs.get("loop", 0), "loop", minimum=0),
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
        # The paths never change under a session, but the thumbnail cache is
        # shared by every request thread, so the LRU still needs a guard.
        self._lock = threading.Lock()
        self._thumbs: OrderedDict[tuple[int, int], bytes] = OrderedDict()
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
        path = at(self.paths, index)
        suffix = path.suffix.lower()
        if suffix in BROWSER_TYPES:
            return path.read_bytes(), suffix
        with Image.open(path) as opened:
            opened.load()
            buffer = BytesIO()
            opened.save(buffer, "PNG")
        return buffer.getvalue(), ".png"

    def thumbnail(self, index: int, width: int = THUMB_WIDTH) -> bytes:
        """A JPEG thumbnail of one frame, cached by frame and width."""
        width = max(48, min(640, width))
        key = (index, width)
        with self._lock:
            cached = self._thumbs.get(key)
            if cached is not None:
                self._thumbs.move_to_end(key)
                return cached

        at(self.paths, index)  # IndexError reaches the page as a 404
        with self._open(index) as opened:
            data = jpeg_thumbnail(flatten_over_white(opened), width)

        with self._lock:
            self._thumbs[key] = data
            while len(self._thumbs) > THUMB_CACHE:
                self._thumbs.popitem(last=False)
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
        order they play) or every frame in order."""
        frames = knobs.get("frames")
        if frames in (None, "", []):
            return list(range(len(self.paths)))
        if not isinstance(frames, list):
            raise Invalid("animate.frames_not_list", "frames must be a list of frame numbers")
        for index in frames:
            if (
                not isinstance(index, int)
                or isinstance(index, bool)
                or not 0 <= index < len(self.paths)
            ):
                raise Invalid(
                    "animate.no_frame",
                    "there is no frame {frame!r}; there are {count}",
                    frame=index,
                    count=len(self.paths),
                )
        return list(frames)

    def plan(self, knobs: dict) -> dict:
        """What Save would write: the played order, the timings, the caveats."""
        args = animation_args(knobs)
        fmt = args["fmt"]
        base = self.base(knobs)

        sizes = {self.sizes[i] for i in base}
        if len(sizes) > 1 and args["resize"] is None:
            shapes = ", ".join(f"{w}x{h}" for w, h in sorted(sizes))
            raise Invalid(
                "animate.sizes_differ",
                "the frames are not all the same size ({sizes}); "
                "set a resize on the page to settle it",
                sizes=shapes,
            )
        size = target_size(self.sizes[base[0]], scale=args["scale"], resize=args["resize"])
        if fmt == "webp" and max(size) > WEBP_MAX_SIDE:
            raise Invalid(
                "animate.webp_too_large",
                "webp cannot store a side longer than {max}px, and this is {width}x{height}",
                max=WEBP_MAX_SIDE,
                width=size[0],
                height=size[1],
            )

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
        if args["reverse"]:
            order, spans = order[::-1], spans[::-1]
        if args["boomerang"] and len(order) >= 3:
            order = order + order[-2:0:-1]
            spans = spans + spans[-2:0:-1]

        effective = quantize_gif(spans) if fmt == "gif" else list(spans)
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
            # Whether the loop jumps where it starts again (animation_builder.seam).
            "seam": loop_seam([self.small(i) for i in order], order),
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
        return write_animation(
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
        cut = cut_frames(self.sheet, read_atlas(self.sheet))
        self._images = [frame.image for frame in cut]
        self.folder = self.sheet
        self.recursive = False
        self.sort = "natural"
        self.force = force
        self.paths = [frame.path for frame in cut]
        self.sizes = [image.size for image in self._images]
        self._lock = threading.Lock()
        self._thumbs: OrderedDict[tuple[int, int], bytes] = OrderedDict()
        self._small: dict[int, Image.Image] = {}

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
        item = {
            "name": name,
            "frames": plan["order"],
            "durations": plan["durations"],
            "loop": plan["loop"],
            "knobs": {key: knobs[key] for key in TIMING_KNOBS if key in knobs},
        }
        animations = self.animations
        names = [a["name"] for a in animations]
        if name != previous and name in names:
            raise Invalid(
                "animate.name_taken",
                "the sheet already has an animation called {name!r}",
                name=name,
            )
        place = previous if previous in names else name
        if place in names:
            animations[names.index(place)] = item
        else:
            animations.append(item)
        return set_animations(self.atlas_file, animations)["animations"]

    def remove(self, name: str) -> list[dict]:
        animations = self.animations
        if name not in [a["name"] for a in animations]:
            raise Invalid(
                "animate.no_such_animation", "the sheet has no animation called {name!r}", name=name
            )
        return set_animations(self.atlas_file, [a for a in animations if a["name"] != name])[
            "animations"
        ]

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
