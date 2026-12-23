"""The background colours a render may be asked for: the names the page and the agents say, and
what each is in hex. Kept in base, since the setting (``render_backdrop``) and the renders
(``features/make/backdrop.py``) both read it.
"""

from __future__ import annotations

import colorsys
import re
from collections.abc import Mapping

# Nothing is asked of the background.
NONE = "none"
# The key colours offered by name, first the default: far from skin, fur, cloth and leaves.
NAMED = {"magenta": "#ff00ff", "green": "#00ff00", "white": "#ffffff"}
DEFAULT = "magenta"
_HEX = re.compile(r"^#[0-9a-f]{6}$")


def cleaned(value: object) -> str | None:
    """``value`` as it is kept: ``none``, a name or ``#rrggbb``; None when it is none of them."""
    if not isinstance(value, str):
        return None
    said = value.strip().lower()
    return said if said == NONE or said in NAMED or _HEX.match(said) else None


def hex_of(value: str | None) -> str | None:
    """The colour itself, None when nothing is asked."""
    if not value or value == NONE:
        return None
    return NAMED.get(value, value)


# The hues a model paints "magenta" and "green" in (degrees), and how full they stay. The page's
# copy is ui/color_model.ts `isKeyColour`.
_KEY_HUES = ((285, 330), (100, 140))
_KEY_LEAST_S, _KEY_LEAST_V = 0.65, 0.7


def is_key_colour(rgb: tuple[int, int, int]) -> bool:
    """Whether ``rgb`` is a magenta or green a background is painted in to be keyed."""
    h, s, v = colorsys.rgb_to_hsv(*(channel / 255 for channel in rgb))
    full = s >= _KEY_LEAST_S and v >= _KEY_LEAST_V
    return full and any(low <= h * 360 <= high for low, high in _KEY_HUES)


def default_of(settings: Mapping[str, object]) -> str:
    """The background asked for when nobody says: the setting's."""
    return cleaned(settings.get("render_backdrop")) or DEFAULT
