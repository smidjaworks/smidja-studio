"""Size and resize as the stages use them: frame-sizer's work (tested there), keyed and refused here.

What only the workbench does: a frame not cut yet is measured as background-remover's default cut
would leave it, and a setting the tool refuses is an ``Invalid`` carrying the tool's code.
"""

from __future__ import annotations

import pytest
from PIL import Image

from sprite_workbench.refusals import Invalid
from sprite_workbench.resize import resize_settings
from sprite_workbench.size import match_height, measure, normalise_set, normalise_settings

BODY = (200, 110, 50, 255)


def uncut() -> Image.Image:
    """A frame never cut: the figure on an opaque green background."""
    frame = Image.new("RGBA", (96, 96), (30, 120, 40, 255))
    frame.paste(BODY, (40, 40, 60, 90))
    return frame


def cutout(height: int) -> Image.Image:
    frame = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    frame.paste(BODY, (38, 90 - height, 58, 90))
    return frame


def test_a_frame_with_no_cut_is_measured_by_what_a_cut_would_keep():
    assert measure(uncut()).height == pytest.approx(50, abs=2)


def test_a_normalise_keys_an_uncut_frame_too():
    _, info = normalise_set([uncut(), cutout(50), cutout(50)], normalise_settings({"target": 50}))
    # Measured on its own alpha, the uncut frame would be 96 tall and rescaled.
    assert info["frames"][0]["height"] == pytest.approx(50, abs=2)
    assert info["scales"][0] is None


def test_a_refused_setting_is_an_invalid_with_the_tools_code():
    with pytest.raises(Invalid) as flag:
        normalise_settings({"flag": 0})
    assert flag.value.code == "size.out_of_range"
    assert flag.value.params == {"field": "flag", "low": 1, "high": 100, "value": 0}

    with pytest.raises(Invalid) as size:
        resize_settings({"width": 5000})
    assert size.value.code == "resize.out_of_range"


def test_a_reference_outside_the_set_is_an_invalid():
    with pytest.raises(Invalid) as outside:
        normalise_set([cutout(48)], normalise_settings({"reference": 5}))
    assert outside.value.code == "size.reference_range"


def test_a_picture_with_nothing_in_it_is_refused_naming_it():
    with pytest.raises(Invalid) as refused:
        match_height(Image.new("RGBA", (32, 32)), 20, name="empty")
    assert refused.value.code == "size.no_character"
    assert refused.value.params == {"name": "empty"}
