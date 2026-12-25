"""Every call of the page that can move which frame set is open waits like one (lib/looks.ts).

The build routes answer for whichever set is open, so what still waits to be sent for the set
(edit's hand work, the scene's layers) goes before another one opens, and the looks on their way
finish first. A call that opens a set without going through ``changing`` or ``changingSet`` loses
that work to a 409. The operations are the ones whose route ends in ``Studio._opened`` or sets
``Studio.active_set``; one added there is added here.
"""

from __future__ import annotations

import re

import pytest

from asset_workbench.features.core.routes.static import STATIC

WIRE = ("lib/api.ts", "stages/build/api.ts")

OPENS_A_SET = (
    "openProject",
    "removeProject",
    "openFrameSet",
    "closeFrameSet",
    "openSheet",
    "newSheet",
    "makeVersionCurrent",
    "buildFrameSet",
    "importFrameSet",
    "mirrorFrameSet",
    "duplicateFrameSet",
    "deriveFrameSet",
    "foldFrameSet",
    "removeFrameSet",
    "renameFrameSet",
    "removeFrameSetIn",
    "renameFrameSetIn",
    "removeFrames",
    "recolourSets",
    "makeLayeredSet",
    "removeSource",
    "openPictureEditor",
    "closePictureEditor",
)

# One call of the wire: from its name to the next one's, both indented by two spaces.
CALL = re.compile(r"^  \w+: .*?(?=^  (?:\w+: |//)|^\};)", re.M | re.S)


def _calls() -> list[str]:
    return [
        call.group(0)
        for name in WIRE
        for call in CALL.finditer((STATIC / name).read_text(encoding="utf-8").replace("\r\n", "\n"))
    ]


@pytest.mark.parametrize("operation", OPENS_A_SET)
def test_a_call_that_moves_the_open_set_goes_through_changing(operation):
    asking = [call for call in _calls() if f'Answer<"{operation}">' in call]
    assert asking, f"no call of the page asks {operation}: is it named otherwise now?"
    for call in asking:
        # openPath asks through projects.open, which does.
        assert re.search(r"\bchanging(Set)?\(|\bprojects\.open\(", call), call
