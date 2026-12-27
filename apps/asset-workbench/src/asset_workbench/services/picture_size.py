"""How tall the character in one library picture stands: its silhouette's box, measured.

The catalog measures a character's portrait (the height it stands at) and the assets measure the
pictures *match size* scales, both the same way: ``sprite_workbench.size.measure`` (the picture's
own cut, else what a cut would keep) on a copy ``SIDE`` long on its longest side, the box
answered in the picture's own pixels. What a place refuses for a picture it cannot open is its own.
"""

from __future__ import annotations

from PIL import Image

from sprite_workbench.size import Measure, measure, told_apart
from sprite_workbench.web.errors import Invalid

# Pictures are measured on a copy this long on its longest side.
SIDE = 1024


def standing(image: Image.Image, name: str) -> Measure:
    """The character's box in ``image``, in its own pixels. Refused, saying ``name``: a picture
    with nothing standing out of it (``size.no_character``), and one not cut yet whose background
    was not found, so its box is the whole canvas (``picture.figure_not_found``)."""
    found = measure(image, max_side=SIDE)
    if not found.height:
        raise Invalid(
            "size.no_character", "nothing stands out of {name}'s background to measure", name=name
        )
    if not told_apart(image, found):
        raise Invalid(
            "picture.figure_not_found",
            "could not tell the figure in {name} from its background; cut the background out first",
            name=name,
        )
    return found
