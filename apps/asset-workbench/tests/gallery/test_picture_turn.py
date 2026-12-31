"""A picture's quick turn over HTTP (POST /assets/picture/turn): the steps laid on in order, kept
as a new asset made from it, or in its place with the old picture kept, dropped."""

from __future__ import annotations

import base64
import io
import urllib.parse
from pathlib import Path

import pytest
from conftest import get_json, post_json, render
from PIL import Image

RED, BLUE = (200, 40, 44, 255), (40, 70, 170, 255)
CLEAR = (0, 0, 0, 0)


def drawn() -> Image.Image:
    """A 4 × 2 picture: red in the top left corner, blue in the bottom right, clear elsewhere."""
    image = Image.new("RGBA", (4, 2), CLEAR)
    image.putpixel((0, 0), RED)
    image.putpixel((3, 1), BLUE)
    return image


def png_of(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def kept_picture(workbench) -> dict:
    data = base64.b64encode(png_of(drawn())).decode()
    status, answer = post_json(
        workbench.base,
        "/assets/import",
        {"files": [{"name": "fox.png", "data": data}], "tags": ["fox"]},
    )
    assert status == 200, answer
    return row_of(workbench, answer["files"][0]["id"])


def row_of(workbench, entry_id: str) -> dict:
    query = urllib.parse.urlencode({"q": "state:all"})
    rows = get_json(workbench.base, f"/assets.json?{query}&rows=full&limit=500")["entries"]
    return next(e for e in rows if e["id"] == entry_id)


def turn(workbench, body: dict) -> tuple[int, dict]:
    return post_json(workbench.base, "/assets/picture/turn", body)


def kept(workbench, body: dict) -> dict:
    status, answer = turn(workbench, body)
    assert status == 200, answer
    return answer


def pixels(file: str) -> Image.Image:
    return Image.open(file).convert("RGBA")


def lineage_of(workbench, entry_id: str) -> dict:
    return get_json(workbench.base, f"/lineage.json?kind=library&id={entry_id}")["item"]


# ---- the steps ----


def test_a_quarter_turn_and_a_flip_are_laid_on_in_order(workbench):
    fox = kept_picture(workbench)

    made = kept(workbench, {"library_id": fox["id"], "steps": [{"op": "right"}, {"op": "flip_x"}]})

    picture = pixels(row_of(workbench, made["id"])["file"])
    assert picture.size == (2, 4)
    # Turned right, red goes to the top right; flipped across, back to the top left.
    assert picture.getpixel((0, 0)) == RED and picture.getpixel((1, 3)) == BLUE
    assert picture.getpixel((1, 0)) == CLEAR


def test_turning_left_puts_the_top_left_corner_at_the_bottom_left(workbench):
    fox = kept_picture(workbench)

    made = kept(workbench, {"library_id": fox["id"], "steps": [{"op": "left"}]})

    picture = pixels(row_of(workbench, made["id"])["file"])
    assert picture.size == (2, 4) and picture.getpixel((0, 3)) == RED
    assert picture.getpixel((1, 0)) == BLUE


def test_a_crop_keeps_its_box_of_the_picture_as_the_steps_before_left_it(workbench):
    fox = kept_picture(workbench)
    steps = [{"op": "flip_y"}, {"op": "crop", "x": 2, "y": 0, "w": 2, "h": 1}]

    made = kept(workbench, {"library_id": fox["id"], "steps": steps})

    picture = pixels(row_of(workbench, made["id"])["file"])
    assert picture.size == (2, 1) and picture.getpixel((1, 0)) == BLUE


def test_steps_that_come_to_nothing_and_a_crop_outside_are_refused(workbench):
    fox = kept_picture(workbench)
    status, refused = turn(
        workbench, {"library_id": fox["id"], "steps": [{"op": "flip_x"}, {"op": "flip_x"}]}
    )
    assert status == 400 and refused["code"] == "picture.nothing_changes"

    outside = {"op": "crop", "x": 3, "y": 0, "w": 2, "h": 1}
    status, refused = turn(workbench, {"library_id": fox["id"], "steps": [outside]})
    assert status == 400 and refused["code"] == "picture.crop_outside"

    status, refused = turn(workbench, {"library_id": fox["id"], "steps": [{"op": "skew"}]})
    assert status == 400
    status, refused = turn(workbench, {"library_id": "nope", "steps": [{"op": "left"}]})
    assert status == 404


# ---- kept as a new asset ----


def test_a_new_asset_is_made_from_the_picture_which_is_untouched(workbench):
    fox = kept_picture(workbench)
    before = Path(fox["file"]).read_bytes()

    made = kept(workbench, {"library_id": fox["id"], "steps": [{"op": "right"}], "keep": "new"})

    assert made["replaced"] is False and made["before"] is None and made["id"] != fox["id"]
    new = row_of(workbench, made["id"])
    assert new["label"] == "fox · edited" and new["tags"] == ["fox", "edited"]
    assert new["state"] == "kept" and (new["width"], new["height"]) == (2, 4)
    assert Path(fox["file"]).read_bytes() == before
    (parent,) = lineage_of(workbench, made["id"])["parents"]
    assert parent["node"]["id"] == fox["id"] and parent["role"] == "edited from"
    assert parent["op"] == "edit" and parent["detail"] == "turned right"


# ---- kept in its place ----


def test_a_replace_keeps_the_id_and_the_old_picture_dropped_and_linked(workbench):
    fox = kept_picture(workbench)
    post_json(workbench.base, "/assets/mark", {"ids": [fox["id"]], "starred": True})
    old_file = fox["file"]

    made = kept(workbench, {"library_id": fox["id"], "steps": [{"op": "left"}], "keep": "replace"})

    assert made["replaced"] is True and made["id"] == fox["id"]
    now = row_of(workbench, fox["id"])
    assert now["file"] != old_file and (now["width"], now["height"]) == (2, 4)
    assert now["starred"] is True and now["tags"] == ["fox"] and now["edited"]
    assert pixels(now["file"]).getpixel((0, 3)) == RED
    before = row_of(workbench, made["before"])
    assert before["state"] == "dropped" and before["label"] == "fox · before"
    assert pixels(before["file"]).size == (4, 2) and pixels(before["file"]).getpixel((0, 0)) == RED
    parents = lineage_of(workbench, fox["id"])["parents"]
    assert [(p["node"]["id"], p["role"], p["op"]) for p in parents] == [
        (made["before"], "before the edit", "edit")
    ]


@pytest.fixture(params=["a library folder", "no library folder"])
def either_library(request, workbench):
    """The workbench with kept pictures copied into a library folder, and with none, where an
    entry is the project's own copy."""
    if request.param == "no library folder":
        assert post_json(workbench.base, "/settings", {"library_path": ""})[0] == 200
    return workbench


def test_the_same_turn_kept_as_new_and_then_in_place_gives_each_its_own_file(either_library):
    fox = kept_picture(either_library)
    turn_left = {"library_id": fox["id"], "steps": [{"op": "left"}]}
    beside = kept(either_library, {**turn_left, "keep": "new"})

    made = kept(either_library, {**turn_left, "keep": "replace"})

    now, new = row_of(either_library, fox["id"]), row_of(either_library, beside["id"])
    assert made["id"] == fox["id"] and new["state"] == "kept" and new["label"] == "fox · edited"
    assert now["file"] != new["file"]
    assert Path(now["file"]).read_bytes() == Path(new["file"]).read_bytes()
    # What the first of them does with its file is no business of the other's.
    assert row_of(either_library, made["before"])["state"] == "dropped"


def test_a_picture_turned_back_and_forth_in_place_keeps_every_picture_it_was(either_library):
    fox = kept_picture(either_library)
    before = []
    for op in ("left", "right", "left", "right"):
        body = {"library_id": fox["id"], "steps": [{"op": op}], "keep": "replace"}
        before.append(kept(either_library, body)["before"])

    now = row_of(either_library, fox["id"])
    assert pixels(now["file"]).tobytes() == drawn().tobytes()
    rows = [now, *(row_of(either_library, entry_id) for entry_id in before)]
    assert len({row["file"] for row in rows}) == len(rows) == 5
    assert [pixels(row["file"]).size for row in rows[1:]] == [(4, 2), (2, 4), (4, 2), (2, 4)]


def test_the_picture_a_replace_puts_aside_leaves_another_asset_showing_it_alone(either_library):
    fox = kept_picture(either_library)
    turned = kept(
        either_library, {"library_id": fox["id"], "steps": [{"op": "left"}], "keep": "new"}
    )
    kept(either_library, {"library_id": fox["id"], "steps": [{"op": "left"}], "keep": "replace"})

    # What is put aside now is the picture ``turned`` shows.
    made = kept(
        either_library, {"library_id": fox["id"], "steps": [{"op": "flip_x"}], "keep": "replace"}
    )

    other = row_of(either_library, turned["id"])
    assert other["state"] == "kept" and other["label"] == "fox · edited"
    put_aside = row_of(either_library, made["before"])
    assert put_aside["id"] != other["id"] and put_aside["file"] != other["file"]


def test_only_a_kept_asset_is_replaced(workbench):
    image = render(workbench, count=1)[0]
    waiting = row_of(workbench, image["id"])  # the assets mirror the render as it is read
    assert waiting["state"] == "to_review"

    status, refused = turn(
        workbench, {"library_id": waiting["id"], "steps": [{"op": "left"}], "keep": "replace"}
    )

    assert status == 400 and refused["code"] == "picture.replace_kept_only"
