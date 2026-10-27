"""Character size: how tall the character is in each frame, and a set brought to one height.

Frames made from video or by a model seldom hold the character at one size, and
an animation shows the difference as the sprite shrinking for a frame. This
measures the character in every frame -- the box of what a background cut would
keep -- finds the frames that sit off the set's own height, and rescales those
so the set lands on one height with the feet (or centre, or top) on one line.

* **measure**: a cutout's alpha is the silhouette. A frame with no transparency
  at all has not been cut yet, so it is keyed with background-remover's default
  and that alpha is measured instead; the answer is what the cut would keep.
* **survey**: the heights of a set, their median, and which frames drift past a
  percentage of it. Poses that change height on purpose (a crouch) are the
  caller's to keep: ``keep`` names frames the survey leaves alone.
* **normalise**: every flagged frame is scaled to the target height about its
  own box, then placed so the anchor line (feet, centre, top) matches the
  other frames'. Frames inside the band keep their pixels. The cell stays
  the size it was unless ``grow`` asks it to fit the largest scaled frame.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass

from PIL import Image

from background_remover import remove_background, sample_key

from .refusals import Invalid

ANCHORS = ("feet", "centre", "top")
RESAMPLES = ("nearest", "smooth")
DEFAULT_FLAG = 10  # percent of the target a frame may drift before it is flagged
MAX_HEIGHT = 4096
ALPHA_FLOOR = 8  # alpha at or under this is not the character (soft edges, stray specks)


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


def silhouette(image: Image.Image) -> Image.Image:
    """The frame's alpha: its own when it has a cut, otherwise what a default cut would leave."""
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    if alpha.getextrema()[0] < 255:
        return alpha
    key = sample_key(rgba, "smooth")
    return remove_background(rgba, key, method="smooth").image.getchannel("A")


def measure(image: Image.Image, *, max_side: int | None = None) -> Measure:
    """The character's box in ``image``: the bounding box of its silhouette.

    ``max_side`` measures a shrunk copy and scales the box back, for a page
    that looks at a whole clip's frames and can spare a pixel or two.
    """
    scale = 1.0
    if max_side and max(image.size) > max_side:
        scale = max_side / max(image.size)
        image = image.resize(
            (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
            Image.Resampling.BILINEAR,
        )
    # A shrunk copy blurs the edge into the margin; only the half-opaque and up is the character.
    floor = 127 if scale != 1.0 else ALPHA_FLOOR
    mask = silhouette(image).point(lambda v: 255 if v > floor else 0)
    box = mask.getbbox()
    if box is not None and scale != 1.0:
        box = (
            round(box[0] / scale),
            round(box[1] / scale),
            round(box[2] / scale),
            round(box[3] / scale),
        )
    return Measure(box)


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
        raise Invalid("size.not_whole", "{field} must be a whole number", field=name)
    try:
        value = int(raw)
    except ValueError:
        raise Invalid(
            "size.not_whole_value",
            "{field} must be a whole number, not {value!r}",
            field=name,
            value=raw,
        ) from None
    if not low <= value <= high:
        raise Invalid(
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
        raise Invalid(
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

    def as_knobs(self) -> dict:
        return {
            "target": "median" if self.target is None else self.target,
            "anchor": self.anchor,
            "flag": self.flag,
            "resample": self.resample,
            "grow": self.grow,
        }


def _frames_list(raw: object, name: str) -> tuple[int, ...]:
    if raw in (None, ""):
        return ()
    if not isinstance(raw, (list, tuple)):
        raise Invalid("size.frames_not_list", "{field} must be a list of frame numbers", field=name)
    try:
        return tuple(sorted({int(i) for i in raw}))
    except (TypeError, ValueError):
        raise Invalid(
            "size.frames_not_list", "{field} must be a list of frame numbers", field=name
        ) from None


def normalise_settings(knobs: dict | None) -> NormaliseSettings | None:
    """The page's knobs as settings, None for no normalise, or raise why not.

    ``knobs``: ``target`` (a height in pixels, or absent for the set's median),
    ``anchor`` (feet, centre or top), ``flag`` (percent), ``resample``
    (nearest or smooth), ``grow`` (the cell grows to fit), and ``force`` and
    ``keep``, lists of frame indices.
    """
    if not knobs:
        return None
    if not isinstance(knobs, dict):
        raise Invalid("size.not_object", "normalise must be an object")
    anchor = knobs.get("anchor") or "feet"
    resample = knobs.get("resample") or "nearest"
    if anchor not in ANCHORS:
        raise Invalid(
            "size.anchor_unknown",
            "anchor must be one of {allowed}, not {value!r}",
            allowed=", ".join(ANCHORS),
            value=anchor,
        )
    if resample not in RESAMPLES:
        raise Invalid(
            "size.resample_unknown",
            "resample must be one of {allowed}, not {value!r}",
            allowed=", ".join(RESAMPLES),
            value=resample,
        )
    target = knobs.get("target")
    if target in (None, "", "median"):
        target = None
    else:
        target = _percent(target, "target", 1, MAX_HEIGHT)
    return NormaliseSettings(
        target=target,
        anchor=anchor,
        flag=_percent(knobs.get("flag", DEFAULT_FLAG), "flag", 1, 100),
        resample=resample,
        grow=bool(knobs.get("grow")),
        force=_frames_list(knobs.get("force"), "force"),
        keep=_frames_list(knobs.get("keep"), "keep"),
    )


def plan(measures: list[Measure], settings: NormaliseSettings) -> tuple[Survey, list[float | None]]:
    """The survey, and per frame the scale it gets (None: its pixels are kept)."""
    found = survey(measures, target=settings.target, flag=settings.flag)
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
    kept = [m for m, s in zip(measures, scales) if s is None and m.box]
    from_these = kept or [m for m in measures if m.box]
    return statistics.median(_anchor_y(m.box, anchor) for m in from_these) if from_these else 0


def normalise_set(
    images: list[Image.Image], settings: NormaliseSettings, measures: list[Measure] | None = None
) -> tuple[list[Image.Image], dict]:
    """Every frame at the set's one height, and what happened on the way.

    A rescaled frame is scaled about its character's box, then moved so its
    anchor line -- feet, centre or top, of the box -- lies where the kept
    frames' median anchor line lies, and its column keeps the box's own
    horizontal centre. The cell is the frames' own size unless ``grow``.
    The info: the survey, ``scales`` per frame, ``cell`` and the knobs.
    """
    frames = [image.convert("RGBA") for image in images]
    measures = measures if measures is not None else [measure(f) for f in frames]
    found, scales = plan(measures, settings)
    info: dict = {**found.as_dict(), **settings.as_knobs(), "scales": scales, "note": None}
    if not frames:
        info["cell"] = None
        return [], info

    filt = Image.Resampling.LANCZOS if settings.resample == "smooth" else Image.Resampling.NEAREST
    line = anchor_line(measures, scales, settings.anchor)
    info["line"] = line

    placed: list[tuple[Image.Image, tuple[int, int]]] = []
    for frame, m, scale in zip(frames, measures, scales):
        if scale is None or m.box is None:
            placed.append((frame, (0, 0)))
            continue
        left, _top, right, _bottom = m.box
        w, h = frame.size
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        scaled = frame.resize((nw, nh), filt)
        # The box's anchor after scaling, then moved onto the line; x keeps the box's centre.
        ay = _anchor_y(m.box, settings.anchor) * nh / h
        cx_old, cx_new = (left + right) / 2, (left + right) / 2 * nw / w
        placed.append((scaled, (round(cx_old - cx_new), round(line - ay))))

    cell = frames[0].size
    if settings.grow:
        cell = (
            max(f.width for f in frames),
            max(max(img.height + off[1], f.height) for (img, off), f in zip(placed, frames)),
        )
    out: list[Image.Image] = []
    for (img, (dx, dy)), original in zip(placed, frames):
        canvas = Image.new("RGBA", cell, (0, 0, 0, 0))
        if img is original:
            canvas.paste(original, (0, 0))
        else:
            canvas.paste(img, (dx, dy))
        out.append(canvas)
    info["cell"] = list(cell)
    changed = sum(1 for s in scales if s is not None)
    if not changed:
        info["note"] = "note: every frame is already within the band, so nothing was rescaled"
    return out, info
