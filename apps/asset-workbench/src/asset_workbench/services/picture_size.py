"""How tall the character in one library picture stands: its silhouette's box, measured.

The catalog measures a character's portrait (the height it stands at) and the assets measure the
pictures *match size* scales, both the same way: ``sprite_workbench.size.measure`` (the picture's
own cut, else what a default cut would keep) on a copy ``SIDE`` long on its longest side, the box
answered in the picture's own pixels. What a place refuses for a picture it cannot open is its own.
"""

from __future__ import annotations

from PIL import Image

from sprite_workbench.size import Measure, measure
from sprite_workbench.web.errors import Invalid

# Pictures are measured on a copy this long on its longest side.
SIDE = 1024


def measured(image: Image.Image) -> Measure:
    """The character's box in ``image``, in its own pixels (no box when nothing stands out)."""
    return measure(image, max_side=SIDE)


def standing(image: Image.Image, name: str) -> Measure:
    """``measured(image)``; a picture with nothing standing out of it is refused
    (``size.no_character``), saying ``name``."""
    found = measured(image)
    if not found.height:
        raise Invalid(
            "size.no_character", "nothing stands out of {name}'s background to measure", name=name
        )
    return found
