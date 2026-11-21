"""Resize: a whole set of frames brought to one pixel-art size.

A sheet and an animation want every frame the same size, so the set is
resized as one: the same trim box, the same scale, the same anchor. The
steps, in order:

* **snap** (the default resample): pixel snap (``pixelsnap``) finds the block
  size the art was painted at -- one detection for the whole set -- and
  takes one colour per block, so the frame is at its art's own size before
  any scaling. ``art`` as the size stops there.
* **trim**: the set is cropped to the union of its frames' opaque boxes, so
  the sprite and not the empty margin fills the size, and a walk cycle stays
  registered (each frame trimmed alone would jitter).
* **fit**: ``pad`` scales the content to fit inside the size and pads with
  transparency, ``crop`` scales it to cover and cuts the overflow, and
  ``stretch`` ignores the aspect. The anchor is the centre or the feet
  (bottom centre), so a character stays on its ground line.

``nearest`` and ``snap`` scale with nearest neighbour, which keeps pixels
hard but makes some wider than others when the step is not whole; the info
then carries a note naming a size that divides evenly. ``smooth`` (Lanczos)
is for art that is not pixel art.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PIL import Image

from .errors import SizeError
from .pixelsnap import detect_pixel_size, snap
from .size import ALPHA_FLOOR

FITS = ("pad", "crop", "stretch")
ANCHORS = ("centre", "feet")
RESAMPLES = ("snap", "nearest", "smooth")
MAX_SIZE = 4096


@dataclass(frozen=True)
class ResizeSettings:
    """One resize, checked. ``width`` and ``height`` are None for ``art``:
    the art's own size, snapped and trimmed but never scaled."""

    width: int | None
    height: int | None
    fit: str = "pad"
    anchor: str = "centre"
    resample: str = "snap"
    trim: bool = True

    @property
    def art(self) -> bool:
        return self.width is None

    @property
    def size(self) -> tuple[int, int]:
        """The size asked for; only a resize that is not ``art`` has one."""
        if self.width is None or self.height is None:
            raise ValueError("an art resize has no size of its own")
        return self.width, self.height

    def as_knobs(self) -> dict:
        """The settings in the page's own words."""
        return {
            "size": "art" if self.art else f"{self.width}x{self.height}",
            "fit": self.fit,
            "anchor": self.anchor,
            "resample": self.resample,
            "trim": self.trim,
        }


def _side(raw: object, name: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise SizeError("resize.not_whole", "{field} must be a whole number of pixels", field=name)
    try:
        value = int(raw)
    except ValueError:
        raise SizeError(
            "resize.not_whole_value",
            "{field} must be a whole number of pixels, not {value!r}",
            field=name,
            value=raw,
        ) from None
    if not 1 <= value <= MAX_SIZE:
        raise SizeError(
            "resize.out_of_range",
            "{field} must be between 1 and {max}, not {value}",
            field=name,
            max=MAX_SIZE,
            value=value,
        )
    return value


def resize_settings(knobs: dict | None) -> ResizeSettings | None:
    """The page's size knobs as settings, None for no resize, or raise why not.

    ``knobs`` is ``{"art": true}`` or ``{"width": .., "height": ..}``, plus
    optional ``fit``, ``anchor``, ``resample`` and ``trim``.
    """
    if not knobs:
        return None
    if not isinstance(knobs, dict):
        raise SizeError("resize.not_object", "size must be an object")
    fit = knobs.get("fit") or "pad"
    anchor = knobs.get("anchor") or "centre"
    resample = knobs.get("resample") or "snap"
    if fit not in FITS:
        raise SizeError(
            "resize.fit_unknown",
            "fit must be one of {allowed}, not {value!r}",
            allowed=", ".join(FITS),
            value=fit,
        )
    if anchor not in ANCHORS:
        raise SizeError(
            "resize.anchor_unknown",
            "anchor must be one of {allowed}, not {value!r}",
            allowed=", ".join(ANCHORS),
            value=anchor,
        )
    if resample not in RESAMPLES:
        raise SizeError(
            "resize.resample_unknown",
            "resample must be one of {allowed}, not {value!r}",
            allowed=", ".join(RESAMPLES),
            value=resample,
        )
    trim = bool(knobs.get("trim", True))
    if knobs.get("art"):
        # The art's own size is reached by snapping; nothing else gets there.
        return ResizeSettings(None, None, fit, anchor, "snap", trim)
    width = _side(knobs.get("width"), "width")
    height = _side(knobs.get("height", width), "height")
    return ResizeSettings(width, height, fit, anchor, resample, trim)


def _union_box(images: list[Image.Image]) -> tuple[int, int, int, int] | None:
    """The smallest box holding every frame's opaque pixels, or None for an empty set.

    Alpha at or under ``ALPHA_FLOOR`` (a soft edge's last specks) is not the sprite, as
    ``size.measure`` has it, so a faint haze does not hold the trim open."""
    floor = [255 if v > ALPHA_FLOOR else 0 for v in range(256)]
    boxes = [box for image in images if (box := image.getchannel("A").point(floor).getbbox())]
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _whole_step(source: int, target: int) -> bool:
    """Whether nearest neighbour maps ``source`` onto ``target`` evenly."""
    if source == target:
        return True
    big, small = max(source, target), min(source, target)
    return big % small == 0


def _even_size(content: tuple[int, int], target: tuple[int, int]) -> tuple[int, int] | None:
    """The size nearest ``target`` that ``content`` reaches in whole steps, or None.

    Going down, that is the largest whole division that still fits (None when
    nothing divides both sides that far); going up, the nearest whole multiple.
    """
    cw, ch = content
    side, goal = max(cw, ch), max(target)
    if side > goal:
        common = math.gcd(cw, ch)
        k = next((k for k in range(math.ceil(side / goal), common + 1) if common % k == 0), None)
        return None if k is None else (cw // k, ch // k)
    k = max(1, round(goal / side))
    return cw * k, ch * k


def _place(
    image: Image.Image, size: tuple[int, int], settings: ResizeSettings, filt
) -> Image.Image:
    """One cropped frame scaled to ``size`` under the fit and the anchor."""
    width, height = size
    if settings.fit == "stretch":
        return image.resize((width, height), filt)
    cw, ch = image.size
    scale = (min if settings.fit == "pad" else max)(width / cw, height / ch)
    nw, nh = max(1, round(cw * scale)), max(1, round(ch * scale))
    scaled = image.resize((nw, nh), filt)
    x = (width - nw) // 2
    y = (height - nh) // 2 if settings.anchor == "centre" else height - nh
    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    # A negative offset (crop) pastes the overflow off the edge, which cuts it.
    out.paste(scaled, (x, y))
    return out


def _scaled_size(content: tuple[int, int], settings: ResizeSettings) -> tuple[int, int]:
    """What the content itself is scaled to, before padding or cropping."""
    cw, ch = content
    width, height = settings.size
    if settings.fit == "stretch":
        return width, height
    scale = (min if settings.fit == "pad" else max)(width / cw, height / ch)
    return max(1, round(cw * scale)), max(1, round(ch * scale))


def resize_set(
    images: list[Image.Image], settings: ResizeSettings
) -> tuple[list[Image.Image], dict]:
    """Every frame at the one size, and what happened on the way.

    The info: ``from`` (the first frame's size), ``art_pixel`` (the block size
    found, 1 for none or when not snapping), ``content`` (the size after the
    snap and the trim), ``to``, the settings, and ``note`` -- an advisory line
    when the result is likely not what was wanted, or None.
    """
    frames = [image.convert("RGBA") for image in images]
    info: dict = {
        "from": list(frames[0].size) if frames else None,
        "art_pixel": 1,
        **settings.as_knobs(),
        "note": None,
    }
    if not frames:
        info.update(content=None, to=None)
        return [], info

    resample = settings.resample
    if resample == "snap":
        block = detect_pixel_size(frames)
        if block > 1:
            frames = [snap(frame, block) for frame in frames]
            info["art_pixel"] = block
        elif settings.art:
            info["note"] = "note: no pixel grid found, so the frames keep their own size"
        else:
            resample = "nearest"
            info["note"] = "note: no pixel grid found, so the frames were resized with nearest"
    info["resample_used"] = resample

    box = _union_box(frames) if settings.trim else None
    if box is None:
        box = (0, 0, max(f.width for f in frames), max(f.height for f in frames))
    # Beyond a smaller frame's edge, crop fills with transparency.
    frames = [frame.crop(box) for frame in frames]
    content = frames[0].size
    info["content"] = list(content)

    if settings.art:
        info["to"] = list(content)
        return frames, info

    target = settings.size
    filt = Image.Resampling.LANCZOS if resample == "smooth" else Image.Resampling.NEAREST
    frames = [_place(frame, target, settings, filt) for frame in frames]
    info["to"] = list(target)

    scaled = _scaled_size(content, settings)
    if (
        resample != "smooth"
        and info["note"] is None
        and not (_whole_step(content[0], scaled[0]) and _whole_step(content[1], scaled[1]))
    ):
        even = _even_size(content, target)
        has_art = info["art_pixel"] > 1
        if even is not None:
            fix = f"{even[0]}×{even[1]} keeps them even" + (
                ", or art for the art's own size" if has_art else ""
            )
        else:
            # Nothing smaller divides the sprite: only its own size or a blend avoids it.
            fix = "art keeps every pixel even" if has_art else "smooth blends them instead"
        info["note"] = (
            f"note: {content[0]}×{content[1]} to {scaled[0]}×{scaled[1]} is not a whole step, "
            f"so some pixels come out wider than others; {fix}"
        )
    return frames, info
