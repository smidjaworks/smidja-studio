"""Recolour a set of frames by its colour groups.

A sprite's hair is not one colour but a ramp of them, dark to light. Turning the hair blue
means moving the whole ramp and keeping its steps, or the shading goes flat. So the work is
in two halves:

* :func:`find_groups` reads every opaque pixel of a set of frames and answers a **group
  table**: the set's colours as *shades*, and the shades gathered by hue into *groups*
  (a material: the hair, the robe), with near-greys, blacks and whites in groups of their own.
* :func:`recolour` moves groups by a **look**: per group a hue turn, a saturation factor and a
  lightness shift, or a target colour. It works in OKLCh, so every shade keeps its place on
  the ramp. Alpha is never touched, and a pixel of a group the look leaves alone comes back
  byte for byte.

**Which group a pixel is in** is decided by the table alone: the group of the shade nearest
to the pixel's colour in OKLab (the first such shade in the table's order when two are as
near). Anything holding the table can therefore say the same, a page drawing a preview
included; :func:`assign` is that rule.

The finding is deterministic and bounded. A set with at most ``EXACT_SHADES`` colours (pixel
art) keeps every colour as a shade. A set with more (a render) is reduced first, to at most
``MAX_COLOURS`` colours (5 bits a channel when it has more than that), which a k-means of
``MAX_SHADES`` centres, started from the same colours every time, then gathers.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import NotRequired, TypedDict, cast

import numpy as np
from PIL import Image

from .earlier import refuse_source, take_out_earlier
from .images import find_images, load
from .paths import folder_seen_from
from .pixelsnap import hex_colour

VERSION = 1

# At most this many groups are found; the smallest are folded into their nearest until so.
MAX_GROUPS = 12
# A set with no more colours than this keeps each one as a shade (pixel art).
EXACT_SHADES = 64
# Otherwise its colours are gathered into this many shades.
MAX_SHADES = 32
# How many colours the gathering reads; a set with more is first counted at 5 bits a channel.
MAX_COLOURS = 4096
# Past this many distinct colours the exact count is given up and only the 5-bit one kept.
EXACT_LIMIT = 65536
KMEANS_ROUNDS = 12

# What a checked table may hold: a person may split groups past what is found.
TABLE_GROUPS = 32
TABLE_SHADES = 256

# OKLCh chroma under which a shade has no hue to speak of (a grey), and the lightness that
# parts the blacks from the greys from the whites.
NEUTRAL_CHROMA = 0.035
BLACK_BELOW = 0.3
WHITE_FROM = 0.85
# Shades whose hues are this close (degrees) are one material; a group spans at most HUE_SPAN.
HUE_GAP = 12.0
HUE_SPAN = 45.0
# Only a shade this vivid says where a material's hue is: a dull one's hue wanders, and would
# bridge two materials. It joins the vivid group whose hue is within DULL_REACH, else its like.
VIVID_CHROMA = 0.08
DULL_REACH = 30.0
# A dull, darker orange is a brown.
BROWN_LIGHTNESS = 0.55
BROWN_CHROMA = 0.12

# A group's tone names its hue; where each ends, in OKLCh degrees.
_TONES = (
    (15.0, "pink"),
    (45.0, "red"),
    (80.0, "orange"),
    (120.0, "yellow"),
    (170.0, "green"),
    (215.0, "teal"),
    (285.0, "blue"),
    (335.0, "purple"),
    (360.0, "pink"),
)
TONES = ("black", "grey", "white", "brown", *dict.fromkeys(name for _, name in _TONES))

_HEX = re.compile(r"#[0-9a-f]{6}")
_GROUP_ID = re.compile(r"g[1-9][0-9]{0,3}")
MAX_NAME = 40

Progress = Callable[[int, int], None]


class Shade(TypedDict):
    """One colour of a group and how many pixels of the set are nearest to it."""

    colour: str
    count: int


class Group(TypedDict):
    """A material: its shades dark to light, the one standing for it, and its tone."""

    id: str
    tone: str
    colour: str
    count: int
    shades: list[Shade]
    # What a person may add; the tool keeps them and reads neither.
    name: NotRequired[str]
    locked: NotRequired[bool]


class GroupTable(TypedDict):
    """A set's colour groups, most pixels first, and what they were found in."""

    version: int
    groups: list[Group]
    frames: int
    pixels: int
    # Distinct opaque colours in the set (of the 5-bit ones when ``reduced``).
    colours: int
    # How many colours the gathering read.
    considered: int
    # The set had more colours than are read one by one.
    reduced: bool
    # How many groups were folded into another to stay within MAX_GROUPS.
    merged: int


class Move(TypedDict, total=False):
    """What happens to one group. ``target`` first (the group's hue and chroma become that
    colour's, each shade keeping its lightness step; ``flat`` fills with it instead), then
    ``hue`` (degrees turned), ``saturation`` (a factor) and ``lightness`` (-100 to 100)."""

    hue: float
    saturation: float
    lightness: float
    target: str
    flat: bool


class Look(TypedDict):
    """Per group id, what happens to it; a group not named stays as it is."""

    groups: dict[str, Move]


# ---- colour ------------------------------------------------------------------

_LINEAR = np.array(
    [
        c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
        for c in range(256)
    ]
)


def oklab(rgb: np.ndarray) -> np.ndarray:
    """``(N, 3)`` sRGB bytes as OKLab (L 0-1)."""
    linear = _LINEAR[rgb.astype(np.intp)]
    r, g, b = linear[:, 0], linear[:, 1], linear[:, 2]
    l_ = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_ = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_ = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return np.stack(
        [
            0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
        ],
        axis=1,
    )


def srgb(lab: np.ndarray) -> np.ndarray:
    """``(N, 3)`` OKLab as sRGB bytes; a colour outside sRGB is clipped a channel at a time."""
    lightness, a, b = lab[:, 0], lab[:, 1], lab[:, 2]
    l_ = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    linear = np.stack(
        [
            4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
            -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
            -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
        ],
        axis=1,
    )
    linear = np.clip(linear, 0.0, 1.0)
    curved = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)
    return np.floor(np.clip(curved, 0.0, 1.0) * 255 + 0.5).astype(np.uint8)


def _lch(lab: np.ndarray) -> np.ndarray:
    """OKLab as lightness, chroma and hue in degrees (0-360)."""
    hue = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360.0
    return np.stack([lab[:, 0], np.hypot(lab[:, 1], lab[:, 2]), hue], axis=1)


def _from_lch(lch: np.ndarray) -> np.ndarray:
    angle = np.radians(lch[:, 2])
    return np.stack([lch[:, 0], lch[:, 1] * np.cos(angle), lch[:, 1] * np.sin(angle)], axis=1)


def _rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


# _pack/_unpack, the chunked nearest-centre search (_nearest) and the weighted k-means
# (_kmeans) are also in palette-extractor's quantize.py (_keys/_rgb, nearest, _kmeans): tools
# stand alone, so each keeps its own; a fix to one is looked for in the other.
def _pack(rgb: np.ndarray) -> np.ndarray:
    wide = rgb.astype(np.uint32)
    return (wide[:, 0] << 16) | (wide[:, 1] << 8) | wide[:, 2]


def _unpack(packed: np.ndarray) -> np.ndarray:
    return np.stack([(packed >> 16) & 255, (packed >> 8) & 255, packed & 255], axis=1).astype(
        np.uint8
    )


# ---- counting the set's colours ----------------------------------------------


class _Histogram:
    """The opaque colours of the frames added so far: one by one while they are few, and
    always at 5 bits a channel too."""

    def __init__(self) -> None:
        self.frames = 0
        self.pixels = 0
        self.keys: np.ndarray | None = np.zeros(0, np.uint32)
        self.counts = np.zeros(0, np.int64)
        self.bin_counts = np.zeros(1 << 15, np.int64)
        self.bin_sums = np.zeros((1 << 15, 3), np.float64)

    def add(self, image: Image.Image) -> None:
        pixels = np.asarray(image.convert("RGBA")).reshape(-1, 4)
        rgb = pixels[pixels[:, 3] > 0][:, :3]
        self.frames += 1
        self.pixels += len(rgb)
        if not len(rgb):
            return
        keys, counts = np.unique(_pack(rgb), return_counts=True)
        self._add_bins(_unpack(keys), counts)
        if self.keys is None:
            return
        merged, inverse = np.unique(np.concatenate([self.keys, keys]), return_inverse=True)
        self.counts = np.bincount(
            inverse, weights=np.concatenate([self.counts, counts]), minlength=len(merged)
        ).astype(np.int64)
        self.keys = merged if len(merged) <= EXACT_LIMIT else None

    def _add_bins(self, rgb: np.ndarray, counts: np.ndarray) -> None:
        small = (rgb >> 3).astype(np.intp)
        index = (small[:, 0] << 10) | (small[:, 1] << 5) | small[:, 2]
        self.bin_counts += np.bincount(index, weights=counts, minlength=1 << 15).astype(np.int64)
        for channel in range(3):
            self.bin_sums[:, channel] += np.bincount(
                index, weights=counts * rgb[:, channel].astype(np.float64), minlength=1 << 15
            )

    def colours(self) -> tuple[np.ndarray, np.ndarray, int, bool]:
        """The colours to gather, their pixel counts, how many the set has, and whether they
        were reduced. Most pixels first, then by colour, so the same set reads the same."""
        if self.keys is not None and len(self.keys) <= MAX_COLOURS:
            rgb, counts, total, reduced = _unpack(self.keys), self.counts, len(self.keys), False
        else:
            held = np.flatnonzero(self.bin_counts)
            counts = self.bin_counts[held]
            rgb = np.floor(self.bin_sums[held] / counts[:, None] + 0.5).astype(np.uint8)
            total, reduced = len(held), True
        order = np.lexsort((_pack(rgb), -counts))
        return rgb[order], counts[order], total, reduced


# ---- shades: every colour, or a k-means of them -----------------------------------


def _nearest(lab: np.ndarray, centres: np.ndarray) -> np.ndarray:
    """For each row of ``lab``, the index of the nearest centre (the first when two tie)."""
    out = np.empty(len(lab), np.intp)
    for start in range(0, len(lab), 8192):
        chunk = lab[start : start + 8192]
        distance = ((chunk[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2)
        out[start : start + 8192] = distance.argmin(axis=1)
    return out


def _seeds(lab: np.ndarray, k: int) -> np.ndarray:
    """``k`` starting centres: the commonest colour, then each time the one furthest from
    every centre so far. No chance in it."""
    chosen = [0]
    distance = ((lab - lab[0]) ** 2).sum(axis=1)
    while len(chosen) < k:
        furthest = int(distance.argmax())
        if distance[furthest] == 0:
            break
        chosen.append(furthest)
        distance = np.minimum(distance, ((lab - lab[furthest]) ** 2).sum(axis=1))
    return lab[chosen]


def _kmeans(lab: np.ndarray, counts: np.ndarray, k: int) -> np.ndarray:
    """Centres of a weighted k-means over ``lab``, started from :func:`_seeds`."""
    centres = _seeds(lab, k)
    weights = counts.astype(np.float64)
    for _ in range(KMEANS_ROUNDS):
        nearest = _nearest(lab, centres)
        totals = np.bincount(nearest, weights=weights, minlength=len(centres))
        sums = np.stack(
            [
                np.bincount(nearest, weights=weights * lab[:, axis], minlength=len(centres))
                for axis in range(3)
            ],
            axis=1,
        )
        held = totals > 0
        moved = sums[held] / totals[held, None]
        if moved.shape == centres.shape and np.allclose(moved, centres, atol=1e-9):
            break
        centres = moved
    return centres


def _shades(rgb: np.ndarray, counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The set's shades and their pixel counts: every colour when they are few, else the
    k-means centres of the ``MAX_COLOURS`` commonest, every colour counted to its nearest."""
    if len(rgb) <= EXACT_SHADES:
        return rgb, counts
    lab = oklab(rgb)
    centres = _kmeans(lab[:MAX_COLOURS], counts[:MAX_COLOURS], MAX_SHADES)
    shade_rgb = _unpack(np.unique(_pack(srgb(centres))))
    nearest = _nearest(lab, oklab(shade_rgb))
    totals = np.bincount(nearest, weights=counts, minlength=len(shade_rgb)).astype(np.int64)
    return shade_rgb[totals > 0], totals[totals > 0]


# ---- groups: shades gathered by hue -------------------------------------------


def _hue_runs(hues: np.ndarray) -> list[list[int]]:
    """Indices of ``hues`` gathered round the circle: a new run where the gap to the shade
    before is over HUE_GAP or the run would span more than HUE_SPAN. It starts after the
    widest gap, so no run is cut by where 0 degrees happens to be."""
    if not len(hues):
        return []
    order = np.argsort(hues, kind="stable")
    turned = hues[order]
    gaps = np.diff(np.concatenate([turned, [turned[0] + 360.0]]))
    start = (int(gaps.argmax()) + 1) % len(order)
    order = np.roll(order, -start)
    turned = (hues[order] - hues[order[0]]) % 360.0
    runs: list[list[int]] = [[int(order[0])]]
    first = 0.0
    for place in range(1, len(order)):
        if turned[place] - turned[place - 1] > HUE_GAP or turned[place] - first > HUE_SPAN:
            runs.append([])
            first = float(turned[place])
        runs[-1].append(int(order[place]))
    return runs


def _apart(hue: float, hues: np.ndarray) -> float:
    """How far ``hue`` is from the nearest of ``hues``, round the circle."""
    turned = np.abs(hues - hue) % 360.0
    return float(np.minimum(turned, 360.0 - turned).min())


def _hued(lch: np.ndarray, coloured: np.ndarray) -> list[list[int]]:
    """The coloured shades by group: a group per run of vivid hues, each dull shade with the
    run it is nearest to, and the dull ones no run reaches in runs of their own."""
    vivid = coloured[lch[coloured, 1] >= VIVID_CHROMA]
    dull = coloured[lch[coloured, 1] < VIVID_CHROMA]
    groups = [[int(vivid[i]) for i in run] for run in _hue_runs(lch[vivid, 2])]
    alone: list[int] = []
    for shade in dull:
        apart = [_apart(float(lch[shade, 2]), lch[group, 2]) for group in groups]
        nearest = min(range(len(groups)), key=lambda place: apart[place], default=None)
        if nearest is None or apart[nearest] > DULL_REACH:
            alone.append(int(shade))
        else:
            groups[nearest].append(int(shade))
    return groups + [[alone[i] for i in run] for run in _hue_runs(lch[alone, 2])]


def _members(lch: np.ndarray) -> list[list[int]]:
    """The shades' indices by group: blacks, greys and whites, then the coloured by hue."""
    neutral = lch[:, 1] < NEUTRAL_CHROMA
    bands = (
        neutral & (lch[:, 0] < BLACK_BELOW),
        neutral & (lch[:, 0] >= BLACK_BELOW) & (lch[:, 0] < WHITE_FROM),
        neutral & (lch[:, 0] >= WHITE_FROM),
    )
    groups = [[int(i) for i in np.flatnonzero(band)] for band in bands]
    groups += _hued(lch, np.flatnonzero(~neutral))
    return [group for group in groups if group]


def tone_of(colour: str) -> str:
    """What a colour is called by its hue, or black, grey or white when it has none."""
    lightness, chroma, hue = _lch(oklab(np.array([_rgb(colour)], np.uint8)))[0]
    if chroma < NEUTRAL_CHROMA:
        return (
            "black" if lightness < BLACK_BELOW else "white" if lightness >= WHITE_FROM else "grey"
        )
    name = next(name for end, name in _TONES if hue < end)
    dull = lightness < BROWN_LIGHTNESS and chroma < BROWN_CHROMA
    return "brown" if dull and name in ("red", "orange") else name


def _standing_for(shades: list[Shade]) -> str:
    """The shade a group is shown and measured by: its middle pixel, counted dark to light."""
    half = sum(shade["count"] for shade in shades) / 2
    seen = 0
    for shade in shades:
        seen += shade["count"]
        if seen >= half:
            return shade["colour"]
    return shades[-1]["colour"]


def _group(shades: list[Shade]) -> Group:
    """A group of ``shades``, ordered dark to light; its id is given once all are known."""
    lightness = oklab(np.array([_rgb(s["colour"]) for s in shades], np.uint8))[:, 0]
    ordered = [
        shades[i]
        for i in sorted(range(len(shades)), key=lambda i: (lightness[i], shades[i]["colour"]))
    ]
    colour = _standing_for(ordered)
    return {
        "id": "",
        "tone": tone_of(colour),
        "colour": colour,
        "count": sum(shade["count"] for shade in ordered),
        "shades": ordered,
    }


def _fold_smallest(groups: list[Group]) -> list[Group]:
    """One group fewer: the one with the fewest pixels joins the group whose colour is nearest."""
    smallest = min(range(len(groups)), key=lambda i: (groups[i]["count"], groups[i]["colour"]))
    gone = groups[smallest]
    rest = groups[:smallest] + groups[smallest + 1 :]
    lab = oklab(np.array([_rgb(g["colour"]) for g in [gone, *rest]], np.uint8))
    nearest = int(((lab[1:] - lab[0]) ** 2).sum(axis=1).argmin())
    rest[nearest] = _group(rest[nearest]["shades"] + gone["shades"])
    return rest


def _numbered(groups: list[Group]) -> list[Group]:
    """Most pixels first, ids ``g1`` on."""
    ordered = sorted(groups, key=lambda group: (-group["count"], group["colour"]))
    return [{**group, "id": f"g{place + 1}"} for place, group in enumerate(ordered)]


def find_groups(
    images: Iterable[Image.Image], *, on_progress: Progress | None = None, total: int = 0
) -> GroupTable:
    """The colour groups of a set of frames (see the module's words). ``on_progress(read,
    total)`` hears each frame read; a set with no opaque pixel answers no groups."""
    seen = _Histogram()
    for image in images:
        seen.add(image)
        if on_progress is not None:
            on_progress(seen.frames, total)
    rgb, counts, colours, reduced = seen.colours()
    table: GroupTable = {
        "version": VERSION,
        "groups": [],
        "frames": seen.frames,
        "pixels": seen.pixels,
        "colours": colours,
        "considered": min(len(rgb), MAX_COLOURS),
        "reduced": reduced,
        "merged": 0,
    }
    if not len(rgb):
        return table
    shade_rgb, shade_counts = _shades(rgb, counts)
    shades: list[Shade] = [
        {"colour": hex_colour(colour), "count": int(count)}
        for colour, count in zip(shade_rgb, shade_counts)
    ]
    groups = [_group([shades[i] for i in run]) for run in _members(_lch(oklab(shade_rgb)))]
    while len(groups) > MAX_GROUPS:
        groups = _fold_smallest(groups)
        table["merged"] += 1
    table["groups"] = _numbered(groups)
    return table


# ---- membership -----------------------------------------------------------------


def _shade_table(table: GroupTable) -> tuple[np.ndarray, np.ndarray]:
    """Every shade of the table as OKLab, in the table's order, and the place of its group."""
    colours = [_rgb(shade["colour"]) for group in table["groups"] for shade in group["shades"]]
    owners = [place for place, group in enumerate(table["groups"]) for _ in group["shades"]]
    return oklab(np.array(colours, np.uint8).reshape(-1, 3)), np.array(owners, np.intp)


def assign(rgb: np.ndarray, table: GroupTable) -> np.ndarray:
    """For each ``(N, 3)`` colour, the place in ``table["groups"]`` of its group: that of the
    nearest shade in OKLab, the first in the table's order when two are as near. -1 for
    every colour when the table has no group."""
    shades, owners = _shade_table(table)
    if not len(shades):
        return np.full(len(rgb), -1, np.intp)
    return owners[_nearest(oklab(rgb), shades)]


# ---- recolouring -----------------------------------------------------------------


def _still(move: Move) -> bool:
    """Whether a move changes nothing."""
    return (
        "target" not in move
        and not move.get("hue")
        and move.get("saturation", 1.0) == 1.0
        and not move.get("lightness")
    )


def _slid(lch: np.ndarray, move: Move) -> np.ndarray:
    """``lch`` with the move's hue turn, saturation factor and lightness shift."""
    out = lch.copy()
    out[:, 0] = np.clip(out[:, 0] + move.get("lightness", 0.0) / 100.0, 0.0, 1.0)
    out[:, 1] = out[:, 1] * move.get("saturation", 1.0)
    out[:, 2] = out[:, 2] + move.get("hue", 0.0)
    return out


def _sliders_rest(move: Move) -> bool:
    return not move.get("hue") and move.get("saturation", 1.0) == 1.0 and not move.get("lightness")


def _towards(lch: np.ndarray, group: Group, colour: str, flat: bool) -> np.ndarray:
    """``lch`` taken to the target ``colour``: its hue; its chroma, scaled as each shade's was to
    the group's own (the target's as it is when the group is a grey); its lightness, plus each
    shade's step from the group's. ``flat`` is the target itself for every pixel."""
    target = _lch(oklab(np.array([_rgb(colour)], np.uint8)))[0]
    out = np.empty_like(lch)
    if flat:
        out[:] = target
        return out
    own = _lch(oklab(np.array([_rgb(group["colour"])], np.uint8)))[0]
    out[:, 0] = np.clip(target[0] + (lch[:, 0] - own[0]), 0.0, 1.0)
    out[:, 1] = target[1] if own[1] < NEUTRAL_CHROMA else lch[:, 1] * (target[1] / own[1])
    out[:, 2] = target[2]
    return out


def moved_colours(rgb: np.ndarray, group: Group, move: Move) -> np.ndarray:
    """``(N, 3)`` colours of ``group`` as ``move`` leaves them."""
    if _still(move) or not len(rgb):
        return rgb
    target, flat = move.get("target"), move.get("flat", False)
    if flat and target is not None and _sliders_rest(move):
        return np.tile(np.array(_rgb(target), np.uint8), (len(rgb), 1))
    lch = _lch(oklab(rgb))
    if target is not None:
        lch = _towards(lch, group, target, flat)
    return srgb(_from_lch(_slid(lch, move)))


def recolour_image(image: Image.Image, table: GroupTable, look: Look) -> Image.Image:
    """``image`` with the look's groups moved. Alpha is as it was; a pixel of a group the look
    does not move, and every wholly see-through pixel, is byte for byte what it was."""
    source = image.convert("RGBA")
    moves = {
        place: (group, look["groups"][group["id"]])
        for place, group in enumerate(table["groups"])
        if group["id"] in look["groups"] and not _still(look["groups"][group["id"]])
    }
    if not moves:
        return source
    pixels = np.asarray(source).copy()
    flat = pixels.reshape(-1, 4)
    seen = np.flatnonzero(flat[:, 3] > 0)
    keys, inverse = np.unique(_pack(flat[seen, :3]), return_inverse=True)
    colours = _unpack(keys)
    owners = assign(colours, table)
    after = colours.copy()
    for place, (group, move) in moves.items():
        chosen = owners == place
        after[chosen] = moved_colours(colours[chosen], group, move)
    flat[seen, :3] = after[inverse]
    return Image.fromarray(pixels, "RGBA")


def recolour(
    images: Iterable[Image.Image],
    table: GroupTable,
    look: Look,
    *,
    on_progress: Progress | None = None,
    total: int = 0,
) -> list[Image.Image]:
    """Every frame with the look's groups moved (see :func:`recolour_image`)."""
    out: list[Image.Image] = []
    for image in images:
        out.append(recolour_image(image, table, look))
        if on_progress is not None:
            on_progress(len(out), total)
    return out


# ---- reading a table and a look from JSON ---------------------------------------


def _colour(raw: object, what: str) -> str:
    if not isinstance(raw, str) or not _HEX.fullmatch(raw.lower()):
        raise ValueError(f"{what} must be a colour like #a1b2c3")
    return raw.lower()


def _count(raw: object, what: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
        raise ValueError(f"{what} must be a whole number, 0 or more")
    return raw


def _number(raw: object, what: str, low: float, high: float) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not low <= raw <= high:
        raise ValueError(f"{what} must be a number from {low:g} to {high:g}")
    return float(raw)


def _checked_group(raw: object) -> Group:
    if not isinstance(raw, dict):
        raise ValueError("a group must be an object")
    held = cast("dict[str, object]", raw)
    group_id = held.get("id")
    if not isinstance(group_id, str) or not _GROUP_ID.fullmatch(group_id):
        raise ValueError("a group's id must look like g1")
    listed = held.get("shades")
    if not isinstance(listed, list) or not listed:
        raise ValueError(f"group {group_id} needs at least one shade")
    shades: list[Shade] = []
    for each in cast("list[object]", listed):
        shade = cast("dict[str, object]", each) if isinstance(each, dict) else {}
        shades.append(
            {
                "colour": _colour(shade.get("colour"), f"a shade of {group_id}"),
                "count": _count(shade.get("count", 0), f"a shade's count in {group_id}"),
            }
        )
    group: Group = {**_group(shades), "id": group_id}
    name = held.get("name")
    if isinstance(name, str) and name.strip():
        group["name"] = name.strip()[:MAX_NAME]
    if held.get("locked") is True:
        group["locked"] = True
    return group


def check_table(raw: object) -> GroupTable:
    """A group table read from JSON, or a ValueError saying what is wrong with it. Each group's
    shades are put dark to light and its colour, tone and count worked out again, so a table a
    person joined or split by hand reads as one that was found."""
    if not isinstance(raw, dict):
        raise ValueError("a group table must be an object")
    held = cast("dict[str, object]", raw)
    listed = held.get("groups")
    if not isinstance(listed, list) or len(cast("list[object]", listed)) > TABLE_GROUPS:
        raise ValueError(f"a group table holds a list of at most {TABLE_GROUPS} groups")
    groups = [_checked_group(each) for each in cast("list[object]", listed)]
    if len({group["id"] for group in groups}) != len(groups):
        raise ValueError("two groups share an id")
    colours = [shade["colour"] for group in groups for shade in group["shades"]]
    if len(colours) > TABLE_SHADES:
        raise ValueError(f"a group table holds at most {TABLE_SHADES} shades")
    if len(set(colours)) != len(colours):
        raise ValueError("a shade is in two groups")
    pixels = sum(group["count"] for group in groups)
    return {
        "version": VERSION,
        "groups": groups,
        "frames": _count(held.get("frames", 0), "frames"),
        "pixels": _count(held.get("pixels", pixels), "pixels"),
        "colours": _count(held.get("colours", len(colours)), "colours"),
        "considered": _count(held.get("considered", len(colours)), "considered"),
        "reduced": held.get("reduced") is True,
        "merged": _count(held.get("merged", 0), "merged"),
    }


def _checked_move(raw: object, group_id: str) -> Move:
    if not isinstance(raw, dict):
        raise ValueError(f"what happens to {group_id} must be an object")
    held = cast("dict[str, object]", raw)
    unknown = sorted(set(held) - {"hue", "saturation", "lightness", "target", "flat"})
    if unknown:
        raise ValueError(f"{group_id}: unknown {', '.join(unknown)}")
    move: Move = {}
    if held.get("hue") is not None:
        move["hue"] = _number(held["hue"], f"{group_id}: hue", -180, 180)
    if held.get("saturation") is not None:
        move["saturation"] = _number(held["saturation"], f"{group_id}: saturation", 0, 4)
    if held.get("lightness") is not None:
        move["lightness"] = _number(held["lightness"], f"{group_id}: lightness", -100, 100)
    if held.get("target") is not None:
        move["target"] = _colour(held["target"], f"{group_id}: target")
    if held.get("flat") is True:
        if "target" not in move:
            raise ValueError(f"{group_id}: flat fills with the target, so it needs one")
        move["flat"] = True
    return move


def check_look(raw: object, table: GroupTable | None = None) -> Look:
    """A look read from JSON, or a ValueError saying what is wrong with it. With ``table``, a
    group the table does not have is refused too."""
    groups = cast("dict[str, object]", raw).get("groups") if isinstance(raw, dict) else None
    if not isinstance(groups, dict):
        raise ValueError('a look is {"groups": {"g1": {"hue": 120}}}')
    known = {group["id"] for group in table["groups"]} if table is not None else None
    look: Look = {"groups": {}}
    for group_id, move in cast("dict[object, object]", groups).items():
        if not isinstance(group_id, str) or not _GROUP_ID.fullmatch(group_id):
            raise ValueError("a look names groups by ids like g1")
        if known is not None and group_id not in known:
            raise ValueError(f"the look moves {group_id}, which the groups do not have")
        look["groups"][group_id] = _checked_move(move, group_id)
    return look


# ---- a folder of frames ----------------------------------------------------------

MANIFEST = "manifest.json"


class RecolouredFile(TypedDict):
    """One frame written: its path under the output folder and how many pixels changed."""

    file: str
    changed: int


class RecolourManifest(TypedDict):
    """What :func:`recolour_folder` did: the folder read, the groups, the look, each file."""

    source: str
    count: int
    table: GroupTable
    look: Look
    files: list[RecolouredFile]


def _opened(paths: Sequence[Path]) -> Iterable[Image.Image]:
    for path in paths:
        yield load(path).image


def folder_groups(
    folder: str | Path,
    *,
    recursive: bool = False,
    sort: str = "natural",
    on_progress: Progress | None = None,
) -> GroupTable:
    """The colour groups of every image in ``folder`` read as one set."""
    paths = find_images(folder, recursive=recursive, sort=sort)
    if not paths:
        raise ValueError(f"no images found in {folder}")
    return find_groups(_opened(paths), on_progress=on_progress, total=len(paths))


def _targets(folder: Path, output: Path, paths: Sequence[Path]) -> list[Path]:
    """Where each image of ``folder`` goes; refused (a ValueError) where it would touch one read."""
    targets = [(output / path.relative_to(folder)).with_suffix(".png") for path in paths]
    refuse_source(folder, output, paths, targets)
    return targets


def recolour_folder(
    folder: str | Path,
    output: str | Path,
    look: Look,
    *,
    table: GroupTable | None = None,
    dry_run: bool = False,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    recursive: bool = False,
    sort: str = "natural",
    on_progress: Progress | None = None,
) -> RecolourManifest:
    """A recoloured copy of ``folder`` in ``output``, a PNG per image under the name it had,
    with a ``manifest.json`` beside them. ``table`` is the groups the look names; without one
    they are found in the folder first, which gives the same ids every time. ``dry_run``
    writes nothing and still counts.

    With ``replace`` the frames an earlier run wrote there (as its manifest lists them) are removed
    once the new ones are written, and no other file; ``on_replaced`` is given how many went (in a
    dry run, would go).
    """
    folder, output = Path(folder), Path(output)
    paths = find_images(folder, recursive=recursive, sort=sort)
    if not paths:
        raise ValueError(f"no images found in {folder}")
    targets = _targets(folder, output, paths)
    if table is None:
        table = find_groups(_opened(paths))
    look = check_look(look, table)
    files: list[RecolouredFile] = []
    for done, (path, target) in enumerate(zip(paths, targets, strict=True), 1):
        before = load(path).image
        after = recolour_image(before, table, look)
        changed = int((np.asarray(before) != np.asarray(after)).any(axis=2).sum())
        files.append({"file": target.relative_to(output).as_posix(), "changed": changed})
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            after.save(target)
        if on_progress is not None:
            on_progress(done, len(paths))
    manifest: RecolourManifest = {
        # From the manifest's folder; absolute when no relative path reaches it (another drive).
        "source": folder_seen_from(folder, output),
        "count": len(files),
        "table": table,
        "look": look,
        "files": files,
    }
    if replace:
        gone = take_out_earlier(folder, output, [*paths, *targets], dry_run=dry_run)
        if on_replaced is not None:
            on_replaced(gone)
    if not dry_run:
        (output / MANIFEST).write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    return manifest
