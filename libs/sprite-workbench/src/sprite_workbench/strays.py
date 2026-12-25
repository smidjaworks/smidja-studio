"""Edit's strays tab: sprite-cleaner's clean (``sprite_cleaner.clean``), a refused setting an ``Invalid``.

What a background removal leaves behind -- background on the cut's edge, loose specks, pinholes,
single odd colours -- found in the frames as the page shows them and taken out, is the tool's work
(``clean-sprites``). Here the page's knobs are its settings, and the background's colour, when the
page names none, is the one that was removed: read off the frame before it was cut
(``EditStage.background_of``).

``find`` answers each frame's finds, and one frame cleaned for the preview; ``run`` is the
operation (``operations.py``). ``keep`` holds, by frame, the ids of the finds the person kept.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING, TypedDict

from PIL import Image

from background_remover import parse_color
from sprite_cleaner import Cleaned, CleanError, CleanSettings, Find, clean, is_cut

from .knobs import whole
from .refusals import Invalid, invalid_on

if TYPE_CHECKING:  # the stage imports the operations, which import this module
    from .edit import EditStage

RGB = tuple[int, int, int]
Frames = dict[int | str, object]
Keep = Mapping[int, Sequence[str]]


class StrayFind(TypedDict):
    """One stray: its id, its kind, its box in the frame ([x, y, w, h]) and its pixels."""

    id: str
    kind: str
    box: list[int]
    pixels: int


class StrayFrame(TypedDict):
    """One frame looked at: what would go, what was kept, how many patches of the background's
    colour inside the sprite are left alone, the background's colour, and whether the frame has
    anything see-through at all (a frame not cut yet has no strays to find)."""

    frame: int
    finds: list[StrayFind]
    kept: list[StrayFind]
    enclosed: int
    background: str | None
    cut: bool


class StraysFound(TypedDict):
    frames: list[StrayFrame]


@dataclass(frozen=True)
class Asked:
    """The page's knobs, checked. ``background`` None is the colour that was removed."""

    leftover: bool
    speck: bool
    pinhole: bool
    odd: bool
    background: RGB | None
    tolerance: int
    speck_size: int
    hole_size: int
    leftover_size: int
    enclosed: bool
    grid: str | int | None


def _grid(raw: object) -> str | int | None:
    if raw in (None, "", "off"):
        return None
    return "auto" if raw == "auto" else whole(raw, "grid", minimum=1)


def asked(knobs: Mapping[str, object]) -> Asked:
    """The page's knobs, a missing one the tool's own default; an ``Invalid`` for a bad one."""
    known = CleanSettings()
    colour = knobs.get("background")
    speck_size = whole(knobs.get("speck_size", known.speck_size), "speck_size", minimum=1)
    return Asked(
        leftover=bool(knobs.get("leftover", True)),
        speck=bool(knobs.get("speck", True)),
        pinhole=bool(knobs.get("pinhole", True)),
        odd=bool(knobs.get("odd", False)),
        background=parse_color(str(colour)) if colour not in (None, "") else None,
        tolerance=whole(knobs.get("tolerance", known.tolerance), "tolerance", minimum=0),
        speck_size=speck_size,
        # The page has one size for both; a host that clears large loose pieces names this one too,
        # or as large a gap between arm and body would be filled.
        hole_size=whole(knobs.get("hole_size", speck_size), "hole_size", minimum=1),
        leftover_size=whole(
            knobs.get("leftover_size", known.leftover_size), "leftover_size", minimum=1
        ),
        enclosed=bool(knobs.get("enclosed", False)),
        grid=_grid(knobs.get("grid")),
    )


@invalid_on(CleanError)
def _settings(ask: Asked, background: RGB | None) -> CleanSettings:
    """The tool's settings for a frame that stood on ``background``; a check turned off is size 0."""
    return CleanSettings(
        speck_size=ask.speck_size if ask.speck else 0,
        hole_size=ask.hole_size if ask.pinhole else 0,
        background=background if ask.leftover else None,
        tolerance=ask.tolerance,
        leftover_size=ask.leftover_size,
        enclosed=ask.enclosed,
        odd=ask.odd,
        grid=ask.grid,
    )


def _cleaned(
    stage: EditStage, index: int, image: Image.Image, ask: Asked, keep: Keep
) -> tuple[Cleaned, RGB | None]:
    background = ask.background or (stage.background_of(index) if ask.leftover else None)
    settings = _settings(ask, background)
    if not is_cut(image):
        return Cleaned(image), background
    return clean(image, settings, keep=frozenset(keep.get(index, ()))), background


def _wire(finds: Iterable[Find]) -> list[StrayFind]:
    return [{"id": f.id, "kind": f.kind, "box": list(f.box), "pixels": f.pixels} for f in finds]


def _chosen(stage: EditStage, indices: Sequence[int] | None) -> list[int]:
    chosen = list(range(len(stage.paths))) if indices is None else list(dict.fromkeys(indices))
    for index in chosen:
        if not 0 <= index < len(stage.paths):
            raise Invalid("clean.no_frame", "no frame {frame} to clean", frame=index + 1)
    return chosen


def find(
    stage: EditStage,
    frames: Frames | None,
    knobs: Mapping[str, object],
    indices: Sequence[int] | None = None,
    keep: Keep | None = None,
) -> StraysFound:
    """What the clean would take out of the frames ``indices`` (all when None), each with the
    page's hand work laid on. Never writes."""
    ask = asked(knobs)
    out: list[StrayFrame] = []
    for index, image in stage.composed_some(frames, _chosen(stage, indices)):
        cleaned, background = _cleaned(stage, index, image, ask, keep or {})
        out.append(
            {
                "frame": index,
                "finds": _wire(cleaned.finds),
                "kept": _wire(cleaned.kept),
                "enclosed": cleaned.enclosed,
                "background": "#{:02x}{:02x}{:02x}".format(*background) if background else None,
                "cut": is_cut(image),
            }
        )
    return {"frames": out}


def cleaned_png(
    stage: EditStage, frames: Frames | None, knobs: Mapping[str, object], index: int, keep: Keep
) -> bytes:
    """Frame ``index`` as the clean would leave it, as a PNG: the tab's preview. Never writes."""
    ((_, image),) = stage.composed_some(frames, _chosen(stage, [index]))
    cleaned, _ = _cleaned(stage, index, image, asked(knobs), keep)
    buffer = BytesIO()
    cleaned.image.save(buffer, "PNG")
    return buffer.getvalue()


def _keep_of(raw: object) -> dict[int, list[str]]:
    """The kept finds off the wire: ids by frame, the frame an int or the string JSON makes of it."""
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise Invalid("clean.keep_malformed", "keep must be lists of find ids by frame")
    out: dict[int, list[str]] = {}
    for index, ids in raw.items():
        if not str(index).isdigit() or not isinstance(ids, (list, tuple)):
            raise Invalid("clean.keep_malformed", "keep must be lists of find ids by frame")
        out[int(str(index))] = [str(one) for one in ids]
    return out


def run(
    stage: EditStage, frames: Frames | None, knobs: dict[str, object], indices: list[int] | None
) -> tuple[list[Image.Image], dict[str, object] | None]:
    """The clean operation: every frame with the hand work, the strays of the ones in ``indices``
    (all when None) taken out, but the ones ``knobs["keep"]`` holds. The anchors stay: no pixel
    moves."""
    ask, keep = asked(knobs), _keep_of(knobs.get("keep"))
    chosen = set(_chosen(stage, indices))
    images, _ = stage.composed_set(frames)
    taken = 0
    for index in sorted(chosen):
        cleaned, _ = _cleaned(stage, index, images[index], ask, keep)
        images[index] = cleaned.image
        taken += len(cleaned.finds)
    if not taken:
        raise Invalid("clean.nothing_found", "there are no strays to take out")
    return images, {"strays": taken, "anchors": stage.anchors()}


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a cleaned set is named after its source, and the mark its version shows."""
    return "clean"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the version's line says: how many strays went."""
    return {"strays": (info or {}).get("strays", 0)}
