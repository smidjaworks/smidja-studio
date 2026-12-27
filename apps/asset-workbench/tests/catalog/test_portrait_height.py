"""A character's standing height measured from its portrait (character_sizes.portrait_height)."""

from __future__ import annotations

import pytest
from conftest import get_answer, make_character
from PIL import Image

from asset_workbench.features.catalog.character_sizes import portrait_height
from sprite_workbench.web.errors import Gone, Invalid, Missing


def snapshot(portrait):
    return {"characters": [{"id": "c", "name": "Fox", "portrait": portrait}], "animations": []}


def test_the_character_is_measured_in_its_portrait_cut_or_not(tmp_path):
    cut = Image.new("RGBA", (100, 200), (0, 0, 0, 0))
    cut.paste((200, 60, 30, 255), (30, 40, 70, 190))
    cut.save(tmp_path / "cut.png")
    plain = Image.new("RGB", (100, 200), (255, 255, 255))
    plain.paste((200, 60, 30), (30, 50, 70, 170))
    plain.save(tmp_path / "plain.png")
    files = {
        "cut": {"file": str(tmp_path / "cut.png")},
        "plain": {"file": str(tmp_path / "plain.png")},
    }

    found = portrait_height(snapshot({"kind": "library", "ref": "cut"}), "c", files.get)
    assert found == {"height": 150, "width": 40, "picture": {"width": 100, "height": 200}}
    # No alpha: the default background cut leaves the character to measure.
    assert (
        portrait_height(snapshot({"kind": "library", "ref": "plain"}), "c", files.get)["height"]
        == 120
    )


def test_no_portrait_a_gone_picture_or_nothing_to_measure_is_refused(tmp_path):
    Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(tmp_path / "empty.png")
    files = {"empty": {"file": str(tmp_path / "empty.png")}}

    with pytest.raises(Invalid) as no_portrait:
        portrait_height(snapshot(None), "c", files.get)
    assert no_portrait.value.code == "catalog.no_portrait"
    with pytest.raises(Missing) as no_entry:
        portrait_height(snapshot({"kind": "library", "ref": "gone"}), "c", files.get)
    assert no_entry.value.code == "library.missing"
    files["lost"] = {"file": str(tmp_path / "lost.png")}
    with pytest.raises(Gone) as no_file:
        portrait_height(snapshot({"kind": "library", "ref": "lost"}), "c", files.get)
    assert no_file.value.code == "library.file_gone"
    with pytest.raises(Invalid) as empty:
        portrait_height(snapshot({"kind": "library", "ref": "empty"}), "c", files.get)
    assert empty.value.code == "size.no_character"
    assert empty.value.params == {"name": "empty"}
    # Not cut, its background lighter in the corners: a cut takes those alone, and leaves the canvas.
    Image.radial_gradient("L").convert("RGB").save(tmp_path / "uncut.png")
    files["uncut"] = {"file": str(tmp_path / "uncut.png")}
    with pytest.raises(Invalid) as uncut:
        portrait_height(snapshot({"kind": "library", "ref": "uncut"}), "c", files.get)
    assert uncut.value.code == "picture.figure_not_found"
    assert uncut.value.params == {"name": "uncut"}
    with pytest.raises(Missing) as nobody:
        portrait_height(snapshot(None), "nobody", files.get)
    assert nobody.value.code == "character.missing"


def test_the_route_answers_a_character_s_portrait_height_or_says_why_not(workbench):
    fox = make_character(workbench.base, "Fox")
    path = "/catalog/characters/{}/portrait-height.json"

    status, answer = get_answer(workbench.base, path.format("nobody"))
    assert (status, answer["code"]) == (404, "character.missing")
    status, answer = get_answer(workbench.base, path.format(fox["id"]))
    assert (status, answer["code"]) == (400, "catalog.no_portrait")
