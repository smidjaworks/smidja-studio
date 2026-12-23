"""The background a render is asked for: a colour that is easy to remove afterwards.

It travels as an argument (``backdrop`` in a render's body: a name, ``#rrggbb`` or ``none``),
never in a prompt file. Said nothing, nothing is asked, so a render from before it was an argument
is made again as it was. Its words are added where a prompt is first sent (a queue, a row's render,
an edit), and never to one that names a background itself: those words win.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated

from PIL import Image
from pydantic import AfterValidator

from sprite_workbench.web.errors import Invalid

from ...backdrops import cleaned, hex_of
from ...model_prompts import Render
from ...services import picture_file
from .palette_use import colour_name, to_rgb

# A prompt that says either word has a background of its own (shared/backdrop.ts asks the same).
_NAMES_ONE = re.compile(r"\b(background|backdrop)s?\b", re.IGNORECASE)


def _known(value: str | None) -> str | None:
    if value is None:
        return None
    kept = cleaned(value)
    if kept is None:
        raise Invalid(
            "render.backdrop_unknown",
            "{value!r} is not a background: say magenta, green, white, none or a colour like #ff00ff",
            value=value,
        )
    return kept


Backdrop = Annotated[str | None, AfterValidator(_known)]


def names_backdrop(prompt: str) -> bool:
    """Whether a prompt says what is behind its subject."""
    return bool(_NAMES_ONE.search(prompt))


def still_asked(prompts: Iterable[str], backdrop: str | None) -> str | None:
    """The background these prompts were asked for: None when every one names its own."""
    return None if all(names_backdrop(prompt) for prompt in prompts) else backdrop


def with_backdrop(prompt: str, backdrop: str | None, *, prompts: Render) -> str:
    """The prompt as it is sent: with the words that ask for the background, unless none is asked
    or the prompt names its own."""
    colour = hex_of(backdrop)
    if colour is None or names_backdrop(prompt):
        return prompt
    # A name said is the name used: "green" (#00ff00) is nearest to lime among the palette's.
    name = backdrop if backdrop and not backdrop.startswith("#") else colour_name(colour)
    words = prompts("backdrop.clause", colour=f"{name} ({colour})")
    return f"{prompt.rstrip().rstrip('.,')}, {words}"


def snap_colours(colours: list[str], backdrop: str | None) -> list[str]:
    """The colours a result is moved to with its background among them; without it the backdrop
    would turn into the sprite colour nearest to it."""
    colour = hex_of(backdrop)
    return [*colours, colour] if colour and colour not in colours else colours


def filled_png(file: Path, backdrop: str | None) -> bytes | None:
    """A see-through picture laid on the background, as a PNG; None when there is nothing to fill
    (no colour is asked, the picture is opaque, or Pillow does not read it). Sent as it is, a
    pipeline reads the colours under the alpha, mostly black."""
    colour = hex_of(backdrop)
    if colour is None:
        return None
    try:
        with Image.open(file) as picture:
            rgba = picture.convert("RGBA")
    except picture_file.UNREADABLE:
        return None
    if rgba.getchannel("A").getextrema()[0] == 255:
        return None
    out = Image.new("RGBA", rgba.size, (*to_rgb(colour), 255))
    out.alpha_composite(rgba)
    return picture_file.png_bytes(out.convert("RGB"))
