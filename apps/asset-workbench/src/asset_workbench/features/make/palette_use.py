"""A colour palette put to work in a render: words in the prompt, a strip of swatches as a source
picture, and the finished pictures snapped to it.

The page names the colours and which of the three to use; this turns that into the plain values
a render keeps (``prompt_suffix``, a ``ref:<file>`` source, ``snap``), as ``character_use`` does
for a character. Each delivery is separate, since they differ in how far a model obeys them: the
words and the strip are asked for, the snap is exact.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from palette_extractor import extract_palette
from PIL import Image
from pydantic import BaseModel, Field, field_validator

from background_remover import remove_background
from sprite_packer.pixelsnap import apply_palette
from sprite_workbench.web.errors import Invalid

from ...model_prompts import Render
from ...services import picture_file
from ...services.references import ref_id, store_reference

MAX_COLOURS = 16
# A source picture slot of a pipeline is the palette's when its title says so.
SLOT = re.compile(r"palette", re.IGNORECASE)
KEYED = 48  # how far off the background a pixel may be and be left out of the colours
SWATCH = 128  # px a side, one swatch in the strip
_HEX = re.compile(r"^#[0-9a-f]{6}$")

# Names a model knows a colour by; a palette colour is told as the nearest of these plus its hex.
_NAMES = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "grey": (128, 128, 128),
    "silver": (192, 192, 192),
    "charcoal": (54, 57, 63),
    "cream": (245, 233, 214),
    "ivory": (250, 246, 232),
    "beige": (222, 203, 176),
    "tan": (194, 158, 112),
    "brown": (110, 70, 40),
    "chestnut": (142, 70, 45),
    "maroon": (110, 25, 40),
    "crimson": (179, 38, 46),
    "red": (220, 40, 40),
    "scarlet": (236, 70, 50),
    "coral": (240, 128, 110),
    "salmon": (245, 160, 140),
    "pink": (245, 170, 195),
    "magenta": (200, 40, 150),
    "plum": (110, 50, 100),
    "purple": (130, 70, 170),
    "violet": (150, 110, 210),
    "lavender": (190, 170, 230),
    "indigo": (60, 50, 130),
    "navy": (25, 35, 90),
    "blue": (50, 90, 200),
    "sky blue": (120, 180, 235),
    "teal": (50, 125, 135),
    "turquoise": (60, 200, 190),
    "cyan": (60, 210, 230),
    "mint": (170, 235, 200),
    "green": (60, 160, 70),
    "olive": (110, 120, 50),
    "forest green": (35, 85, 50),
    "lime": (170, 220, 60),
    "yellow": (240, 220, 70),
    "gold": (240, 194, 122),
    "amber": (240, 170, 40),
    "orange": (240, 130, 40),
    "rust": (170, 80, 40),
    "peach": (250, 200, 160),
    "ink": (46, 42, 59),
}


class PaletteUse(BaseModel):
    colors: list[str] = Field(min_length=1, max_length=MAX_COLOURS)
    # Write the colours into every prompt.
    prompt: bool = True
    # Give the pipeline's "palette" source picture a strip of the colours.
    picture: bool = False
    # Move every finished picture's pixels to the nearest palette colour.
    snap: bool = False

    @field_validator("colors")
    @classmethod
    def _hex(cls, colors: list[str]) -> list[str]:
        out = []
        for colour in colors:
            colour = colour.strip().lower()
            if not _HEX.match(colour):
                raise Invalid(
                    "palette.not_a_colour", "{colour!r} is not a colour like #b3262e", colour=colour
                )
            if colour not in out:
                out.append(colour)
        return out


def to_rgb(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def colour_name(colour: str) -> str:
    """The nearest everyday name for ``#rrggbb``."""
    r, g, b = to_rgb(colour)
    # Weighted so greens and reds count for more than blues, as the eye does.
    return min(
        _NAMES,
        key=lambda n: (
            2 * (r - _NAMES[n][0]) ** 2 + 4 * (g - _NAMES[n][1]) ** 2 + 3 * (b - _NAMES[n][2]) ** 2
        ),
    )


def palette_clause(colors: list[str], *, prompts: Render) -> str:
    """The words that ask an image model for the colours (``palette.clause``)."""
    return prompts("palette.clause", colours=[f"{colour_name(c)} ({c})" for c in colors])


def swatch_strip(colors: list[str]) -> bytes:
    """A PNG of the colours side by side, each a square."""
    strip = Image.new("RGB", (SWATCH * len(colors), SWATCH))
    for at, colour in enumerate(colors):
        strip.paste(to_rgb(colour), (at * SWATCH, 0, (at + 1) * SWATCH, SWATCH))
    return picture_file.png_bytes(strip)


def extract(file: Path, count: int, *, accents: str, without: str | None = None) -> list[str]:
    """Up to ``count`` colours that stand for a picture, as ``#rrggbb``, most important first.

    palette-extractor chooses them, as ``extract-palette -m kmeans --order importance
    --accents <accents>`` does: ``keep`` keeps a small bright colour (eyes, a gem) among the
    few, ``fold`` gives the colours that cover the picture best. ``without`` is the background
    (``#rrggbb``) the picture was asked for: taken out first, since it is no colour of the subject.
    """
    with Image.open(file) as opened:
        image = (
            remove_background(opened, to_rgb(without), method="pixel", tolerance=KEYED).image
            if without
            else opened
        )
        try:
            palette = extract_palette(
                [image],
                colors=max(1, min(count, MAX_COLOURS)),
                method="kmeans",
                order="importance",
                accents=accents,
            )
        except ValueError:  # every pixel clear: nothing to take a colour from
            raise Invalid(
                "palette.clear_picture", "the picture is clear all over; there is no colour to take"
            ) from None
    return [colour.hex for colour in palette.colours]


def snap_file(file: Path, colors: list[str]) -> None:
    """Move the picture's colours to the palette's. The picture as it was is kept beside it as
    ``<name>.unsnapped<ext>``, once, so a second snap never overwrites the first original."""
    keep = file.with_name(f"{file.stem}.unsnapped{file.suffix}")
    if not keep.exists():
        shutil.copyfile(file, keep)
    with Image.open(keep) as original:
        snapped = apply_palette(original, [to_rgb(c) for c in colors])
    if file.suffix.lower() in (".jpg", ".jpeg"):
        snapped = snapped.convert("RGB")
    snapped.save(file)


def apply_palette_use(
    use: PaletteUse, *, project: Path, wanted: list[dict], chosen: dict | None, prompts: Render
) -> dict:
    """What ``use`` changes in a queue body: ``prompt_suffix``, ``sources``, ``snap`` and ``palette``.

    ``wanted`` is the pipeline's source-image nodes (``{node, label}``); the ones titled "palette"
    are the strip's, the others are left to the page.
    """
    slots = [w["node"] for w in wanted if SLOT.search(w.get("label") or "")]
    sources = dict(chosen or {})
    if slots and not use.picture:
        raise Invalid(
            "palette.slot_unused",
            "this pipeline has a palette picture slot; turn on 'send it as a picture' "
            "or choose a pipeline without one",
        )
    if use.picture:
        if not slots:
            raise Invalid(
                "palette.no_slot",
                "this pipeline has no source picture titled 'palette' to put the colours in",
            )
        strip = ref_id(store_reference(project, swatch_strip(use.colors), ".png"))
        for node in slots:
            sources[node] = strip
    return {
        "prompt_suffix": palette_clause(use.colors, prompts=prompts) if use.prompt else None,
        "sources": sources or None,
        "snap": use.colors if use.snap else None,
        "palette": {"colors": use.colors},
    }


def resolved_palette(body: dict, *, studio, comfy, prompts: Render) -> dict:
    """A queue body with its ``use_palette`` (if any) turned into plain values. With none, a pipeline
    that has a palette slot is refused here, since nothing can fill it."""
    use = body.get("use_palette")
    plain = {k: v for k, v in body.items() if k != "use_palette"}
    wanted = studio.generate.sources(comfy.resolve_workflow(plain["workflow"], studio.folder))
    if not use:
        if any(SLOT.search(w.get("label") or "") for w in wanted):
            raise Invalid(
                "palette.slot_off",
                "this pipeline has a palette picture slot; turn the palette on and send it as a picture",
            )
        return plain
    use = PaletteUse.model_validate(use)
    return {
        **plain,
        **apply_palette_use(
            use,
            project=studio.folder,
            wanted=wanted,
            chosen=plain.get("sources"),
            prompts=prompts,
        ),
    }
