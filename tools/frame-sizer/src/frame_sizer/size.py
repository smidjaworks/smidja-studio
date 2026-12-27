"""Character size: how tall the character is in each frame, and a set brought to one height.

Frames made from video or by a model seldom hold the character at one size, and
an animation shows the difference as the sprite shrinking for a frame. This
measures the character in every frame -- the box of its silhouette -- finds the
frames that sit off the set's own height, and rescales those so the set lands on
one height with the feet (or centre, or top) on one line.

* **measure**: a cutout's alpha is the silhouette (``alpha_of``). A frame with no
  transparency at all has not been cut, so its box is the whole frame; cut it
  first (``remove-background``), or hand ``measure`` a ``silhouette`` of your own
  (asset-workbench keys an uncut frame with background-remover's default).
* **survey**: the heights of a set, their median, and which frames drift past a
  percentage of it. Poses that change height on purpose (a crouch) are the
  caller's to keep: ``keep`` names frames the survey leaves alone.
* **normalise**: every flagged frame is scaled to the target height about its
  own box, then placed so the anchor line (feet, centre, top) matches the
  other frames'. Frames inside the band keep their pixels. The cell stays
  the size it was (the frames must share one) unless ``grow`` asks it to fit
  every frame and every scaled character.
  The target is the set's median, a height, or one frame's own height
  (``reference``): the frames a zoom made big go back to that frame's.
* **match_height**: one picture's character brought to a height, the picture
  keeping its canvas: scaled about its box, its anchor line and the box's
  centre where they were; room that opens is see-through, what passes the
  edge is cut (a frame a video zoomed in on, matched to another picture).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from PIL import Image

from .errors import SizeError

Silhouette = Callable[[Image.Image], Image.Image]

ANCHORS = ("feet", "centre", "top")
RESAMPLES = ("nearest", "smooth")
DEFAULT_FLAG = 10  # percent of the target a frame may drift before it is flagged
MAX_HEIGHT = 4096
ALPHA_FLOOR = 8  # alpha at or under this is not the character (soft edges, stray specks)
# A pixel is see-through when its alpha is under this: image models save whole pictures, background
# and all, a shade under opaque.
SEE_THROUGH = 128


@dataclass(frozen=True)
class Measure:
    """One frame's character box, in the frame's own pixels. ``None`` fields: nothing found."""

    box: tuple[int, int, int, int] | None  # left, top, right, bottom (right and bottom exclusive)

    @property
    def height(self) -> int:
        return 0 if self.box is None else self.box[3] - self.box[1]

    @property
    def width(self) -> int:
        return 0 if self.box is None else self.box[2] - self.box[0]

    @property
    def foot(self) -> int | None:
        """The row the character stands on: the last row with a pixel in it."""
        return None if self.box is None else self.box[3] - 1

    def as_dict(self) -> dict:
        return {
            "height": self.height,
            "width": self.width,
            "top": None if self.box is None else self.box[1],
            "foot": self.foot,
            "left": None if self.box is None else self.box[0],
        }


def alpha_of(image: Image.Image) -> Image.Image:
    """The frame's own alpha: the silhouette of a cutout."""
    return image.convert("RGBA").getchannel("A")


def is_cut(image: Image.Image) -> bool:
    """Whether anything in the frame is see-through, so its alpha says where the character is."""
    low, _high = cast("tuple[int, int]", alpha_of(image).getextrema())
    return low < SEE_THROUGH


def measure(
    image: Image.Image, *, max_side: int | None = None, silhouette: Silhouette = alpha_of
) -> Measure:
    """The character's box in ``image``: the bounding box of its silhouette.

    ``max_side`` measures a shrunk copy and scales the box back, for a page
    that looks at a whole clip's frames and can spare a pixel or two.
    ``silhouette`` turns a frame into the mask measured (the frame's alpha by default).
    """
    width, height = image.size
    shrunk = bool(max_side) and max(image.size) > cast(int, max_side)
    if shrunk:
        scale = cast(int, max_side) / max(image.size)
        image = image.resize(
            (max(1, round(width * scale)), max(1, round(height * scale))),
            Image.Resampling.BILINEAR,
        )
    # A shrunk copy blurs the edge into the margin; only the half-opaque and up is the character.
    floor = 127 if shrunk else ALPHA_FLOOR
    mask = silhouette(image).point([255 if v > floor else 0 for v in range(256)])
    box = mask.getbbox()
    if box is not None and shrunk:
        box = _scaled_back(box, image.size, (width, height))
    return Measure(box)


def _scaled_back(
    box: tuple[int, int, int, int], shrunk: tuple[int, int], size: tuple[int, int]
) -> tuple[int, int, int, int]:
    """A box found on a shrunk copy, in the original's pixels: each axis by its own scale (the
    copy's sides were rounded apart), kept inside the original."""
    across, down = size[0] / shrunk[0], size[1] / shrunk[1]
    return (
        min(size[0], round(box[0] * across)),
        min(size[1], round(box[1] * down)),
        min(size[0], round(box[2] * across)),
        min(size[1], round(box[3] * down)),
    )


@dataclass(frozen=True)
class Survey:
    """The heights of a set against its own median."""

    measures: list[Measure]
    target: int  # the height frames are compared with
    flag: int  # percent
    flagged: list[int]  # frame indices past the band

    @property
    def heights(self) -> list[int]:
        return [m.height for m in self.measures]

    def drift(self, index: int) -> float:
        """How far frame ``index`` is from the target, as a share of it (-0.31 is 31% shorter)."""
        return (self.measures[index].height - self.target) / self.target if self.target else 0.0

    def as_dict(self) -> dict:
        heights = [h for h in self.heights if h]
        return {
            "frames": [
                {**m.as_dict(), "drift": round(self.drift(i), 4), "off": i in self.flagged}
                for i, m in enumerate(self.measures)
            ],
            "median": self.target,
            "min": min(heights) if heights else 0,
            "max": max(heights) if heights else 0,
            "flag": self.flag,
            "flagged": self.flagged,
        }


def median_height(measures: list[Measure]) -> int:
    """The set's own height: the median of the frames that have a character in them."""
    heights = [m.height for m in measures if m.height]
    return round(statistics.median(heights)) if heights else 0


def _percent(raw: object, name: str, low: int, high: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise SizeError("size.not_whole", "{field} must be a whole number", field=name)
    try:
        value = int(raw)
    except ValueError:
        raise SizeError(
            "size.not_whole_value",
            "{field} must be a whole number, not {value!r}",
            field=name,
            value=raw,
        ) from None
    if not low <= value <= high:
        raise SizeError(
            "size.out_of_range",
            "{field} must be between {low} and {high}, not {value}",
            field=name,
            low=low,
            high=high,
            value=value,
        )
    return value


def survey(
    measures: list[Measure], *, target: int | None = None, flag: int = DEFAULT_FLAG
) -> Survey:
    """Which frames of ``measures`` sit more than ``flag`` percent off ``target`` (the median by default)."""
    flag = _percent(flag, "flag", 1, 100)
    if target is None:
        target = median_height(measures)
    elif not 1 <= target <= MAX_HEIGHT:
        raise SizeError(
            "size.target_range",
            "target must be between 1 and {max}, not {value}",
            max=MAX_HEIGHT,
            value=target,
        )
    out = [
        i
        for i, m in enumerate(measures)
        if m.height and target and abs(m.height - target) * 100 > flag * target
    ]
    return Survey(measures, target, flag, out)


@dataclass(frozen=True)
class NormaliseSettings:
    """One normalise, checked. ``target`` None is the set's median."""

    target: int | None = None
    anchor: str = "feet"
    flag: int = DEFAULT_FLAG
    resample: str = "nearest"
    grow: bool = False
    # Frame indices forced either way: ``force`` rescaled though inside the band, ``keep`` left alone.
    force: tuple[int, ...] = ()
    keep: tuple[int, ...] = ()
    # A frame (by position) whose own height is the target, instead of ``target``.
    reference: int | None = None

    def as_knobs(self) -> dict:
        target = "median" if self.target is None else self.target
        return {
            "target": "frame" if self.reference is not None else target,
            "reference": self.reference,
            "anchor": self.anchor,
            "flag": self.flag,
            "resample": self.resample,
            "grow": self.grow,
        }


def _frames_list(raw: object, name: str) -> tuple[int, ...]:
    if raw in (None, ""):
        return ()
    if not isinstance(raw, (list, tuple)):
        raise SizeError(
            "size.frames_not_list", "{field} must be a list of frame numbers", field=name
        )
    try:
        return tuple(sorted({int(i) for i in raw}))
    except (TypeError, ValueError):
        raise SizeError(
            "size.frames_not_list", "{field} must be a list of frame numbers", field=name
        ) from None


def _check_anchor_resample(anchor: object, resample: object) -> None:
    """Refuse an anchor or a resample this module does not know."""
    if anchor not in ANCHORS:
        raise SizeError(
            "size.anchor_unknown",
            "anchor must be one of {allowed}, not {value!r}",
            allowed=", ".join(ANCHORS),
            value=anchor,
        )
    if resample not in RESAMPLES:
        raise SizeError(
            "size.resample_unknown",
            "resample must be one of {allowed}, not {value!r}",
            allowed=", ".join(RESAMPLES),
            value=resample,
        )


def normalise_settings(knobs: dict | None) -> NormaliseSettings | None:
    """The page's knobs as settings, None for no normalise, or raise why not.

    ``knobs``: ``target`` (a height in pixels, or absent for the set's median),
    ``reference`` (a frame's position, whose own height is the target instead),
    ``anchor`` (feet, centre or top), ``flag`` (percent), ``resample``
    (nearest or smooth), ``grow`` (the cell grows to fit), and ``force`` and
    ``keep``, lists of frame indices.
    """
    if not knobs:
        return None
    if not isinstance(knobs, dict):
        raise SizeError("size.not_object", "normalise must be an object")
    anchor = knobs.get("anchor") or "feet"
    resample = knobs.get("resample") or "nearest"
    _check_anchor_resample(anchor, resample)
    target = knobs.get("target")
    if target in (None, "", "median", "frame"):
        target = None
    else:
        target = _percent(target, "target", 1, MAX_HEIGHT)
    reference = knobs.get("reference")
    if reference is not None:
        reference = _percent(reference, "reference", 0, 100_000)
    return NormaliseSettings(
        reference=reference,
        target=target,
        anchor=anchor,
        flag=_percent(knobs.get("flag", DEFAULT_FLAG), "flag", 1, 100),
        resample=resample,
        grow=bool(knobs.get("grow")),
        force=_frames_list(knobs.get("force"), "force"),
        keep=_frames_list(knobs.get("keep"), "keep"),
    )


def reference_height(measures: list[Measure], reference: int) -> int:
    """The height of frame ``reference``, the target of a normalise to a frame."""
    if not 0 <= reference < len(measures):
        raise SizeError(
            "size.reference_range",
            "the reference must be a frame of the set, 1 to {count}, not {value}",
            count=len(measures),
            value=reference + 1,
        )
    if not measures[reference].height:
        raise SizeError(
            "size.reference_empty",
            "frame {frame} has no character to measure, so it cannot be the reference",
            frame=reference + 1,
        )
    return measures[reference].height


def plan(measures: list[Measure], settings: NormaliseSettings) -> tuple[Survey, list[float | None]]:
    """The survey, and per frame the scale it gets (None: its pixels are kept)."""
    target = settings.target
    if settings.reference is not None:
        target = reference_height(measures, settings.reference)
    found = survey(measures, target=target, flag=settings.flag)
    scales: list[float | None] = []
    for i, m in enumerate(measures):
        rescaled = (i in found.flagged or i in settings.force) and i not in settings.keep
        scales.append(found.target / m.height if rescaled and m.height else None)
    return found, scales


def _anchor_y(box: tuple[int, int, int, int], anchor: str) -> float:
    return {"feet": box[3], "centre": (box[1] + box[3]) / 2, "top": box[1]}[anchor]


def anchor_line(measures: list[Measure], scales: list[float | None], anchor: str) -> float:
    """The row the anchors meet on: the median anchor of the frames that keep their pixels,
    else of every frame with a character in it."""
    kept = [m.box for m, s in zip(measures, scales) if s is None and m.box is not None]
    from_these = kept or [m.box for m in measures if m.box is not None]
    return statistics.median(_anchor_y(box, anchor) for box in from_these) if from_these else 0


def _cell(
    frames: list[Image.Image], landed: list[tuple[int, int, int, int]], *, grow: bool
) -> tuple[tuple[int, int], tuple[int, int]]:
    """The cell every frame is drawn on, and how far each is moved onto it.

    Without ``grow`` the frames must share one size, which is the cell (a smaller frame would be
    padded and a larger one cut, so mixed sizes are refused). With it the cell is the union of
    the frames and of where each rescaled character landed, moved so nothing is above or left
    of the cell."""
    if not grow:
        sizes = sorted({f.size for f in frames})
        if len(sizes) > 1:
            raise SizeError(
                "size.mixed_sizes",
                "the frames are not all one size ({sizes}); grow the cell to take them all",
                sizes=", ".join(f"{w}x{h}" for w, h in sizes),
            )
        return frames[0].size, (0, 0)
    left = min(box[0] for box in landed)
    top = min(box[1] for box in landed)
    right = max(box[2] for box in landed)
    bottom = max(box[3] for box in landed)
    return (right - left, bottom - top), (-left, -top)


def normalise_set(
    images: list[Image.Image],
    settings: NormaliseSettings,
    measures: list[Measure] | None = None,
    *,
    silhouette: Silhouette = alpha_of,
) -> tuple[list[Image.Image], dict]:
    """Every frame at the set's one height, and what happened on the way.

    A rescaled frame is scaled about its character's box, then moved so its
    anchor line -- feet, centre or top, of the box -- lies where the kept
    frames' median anchor line lies, and its column keeps the box's own
    horizontal centre. The cell is the frames' own size (frames of mixed sizes are refused,
    ``size.mixed_sizes``) unless ``grow``, which fits the cell around every frame and every
    rescaled character, moving them all down or right when one would pass the top or left.
    The info: the survey, ``scales`` per frame, ``cell`` and the knobs.
    """
    frames = [image.convert("RGBA") for image in images]
    if measures is None:
        measures = [measure(f, silhouette=silhouette) for f in frames]
    found, scales = plan(measures, settings)
    info: dict = {**found.as_dict(), **settings.as_knobs(), "scales": scales, "note": None}
    if not frames:
        info["cell"] = None
        return [], info

    filt = Image.Resampling.LANCZOS if settings.resample == "smooth" else Image.Resampling.NEAREST
    line = anchor_line(measures, scales, settings.anchor)
    info["line"] = line

    placed: list[tuple[Image.Image, tuple[int, int]]] = []
    # Where each frame's character lands, to size a grown cell by.
    landed: list[tuple[int, int, int, int]] = [(0, 0, f.width, f.height) for f in frames]
    for frame, m, scale in zip(frames, measures, scales):
        if scale is None or m.box is None:
            placed.append((frame, (0, 0)))
            continue
        left, top, right, bottom = m.box
        w, h = frame.size
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        scaled = frame.resize((nw, nh), filt)
        # The box's anchor after scaling, then moved onto the line; x keeps the box's centre.
        ay = _anchor_y(m.box, settings.anchor) * nh / h
        cx_old, cx_new = (left + right) / 2, (left + right) / 2 * nw / w
        dx, dy = round(cx_old - cx_new), round(line - ay)
        placed.append((scaled, (dx, dy)))
        landed.append(
            (
                math.floor(left * nw / w) + dx,
                math.floor(top * nh / h) + dy,
                math.ceil(right * nw / w) + dx,
                math.ceil(bottom * nh / h) + dy,
            )
        )

    cell, shift = _cell(frames, landed, grow=settings.grow)
    out: list[Image.Image] = []
    for img, (dx, dy) in placed:
        canvas = Image.new("RGBA", cell, (0, 0, 0, 0))
        canvas.paste(img, (dx + shift[0], dy + shift[1]))
        out.append(canvas)
    info["cell"] = list(cell)
    changed = sum(1 for s in scales if s is not None)
    if not changed:
        info["note"] = "note: every frame is already within the band, so nothing was rescaled"
    return out, info


def match_height(
    image: Image.Image,
    target: int,
    *,
    anchor: str = "feet",
    resample: str = "nearest",
    found: Measure | None = None,
    name: str = "the picture",
    silhouette: Silhouette = alpha_of,
) -> tuple[Image.Image, float]:
    """``image`` with its character ``target`` pixels tall, on the canvas it had, and the scale.
    A picture with nothing standing out of it is refused (``size.no_character``), saying ``name``.

    The picture is scaled about its character's box (``found``, measured when not given): the
    box's anchor line (feet, centre or top) stays on the row it was on and the box's centre on
    its column, so the character stands where it stood. Room that opens is see-through and what
    passes the edge is cut. A character already ``target`` tall gives the picture back as it is.
    """
    _check_anchor_resample(anchor, resample)
    target = _percent(target, "target", 1, MAX_HEIGHT)
    rgba = image.convert("RGBA")
    found = found if found is not None else measure(rgba, silhouette=silhouette)
    if found.box is None:
        raise SizeError(
            "size.no_character", "nothing stands out of {name}'s background to measure", name=name
        )
    scale = target / found.height
    if found.height == target:
        return rgba, 1.0
    w, h = rgba.size
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    filt = Image.Resampling.LANCZOS if resample == "smooth" else Image.Resampling.NEAREST
    scaled = rgba.resize((nw, nh), filt)
    left, _top, right, _bottom = found.box
    line = _anchor_y(found.box, anchor)
    centre = (left + right) / 2
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(scaled, (round(centre - centre * nw / w), round(line - line * nh / h)))
    return canvas, scale
