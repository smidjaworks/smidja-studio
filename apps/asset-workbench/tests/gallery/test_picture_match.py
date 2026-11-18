"""Match size over HTTP (POST /assets/picture/measure, match, and edit/keep's ``match``): the
character in a picture measured, the catalog character it is of named with its standing height,
and pictures scaled so their character is a reference's height on the canvas they had, the feet
where they stood (TODO canvas 2026-11-18-b, S1 S2 S4)."""

from __future__ import annotations

import base64

from conftest import post_json
from PIL import Image

from gallery.test_picture_edit import open_editor, save_in_editor
from gallery.test_picture_turn import lineage_of, pixels, png_of, row_of
from sprite_workbench.size import measure

BODY = (200, 110, 50, 255)


def figure(height: int, *, cell: int = 96, foot: int = 90) -> Image.Image:
    """A figure ``height`` tall, 20 wide, standing on row ``foot`` of a transparent square."""
    image = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    left = (cell - 20) // 2
    for y in range(foot - height, foot):
        for x in range(left, left + 20):
            image.putpixel((x, y), BODY)
    return image


def imported(workbench, pictures: dict[str, Image.Image]) -> list[dict]:
    files = [
        {"name": f"{name}.png", "data": base64.b64encode(png_of(image)).decode()}
        for name, image in pictures.items()
    ]
    status, answer = post_json(workbench.base, "/assets/import", {"files": files})
    assert status == 200, answer
    return [row_of(workbench, f["id"]) for f in answer["files"]]


def test_the_character_in_each_picture_is_measured_in_its_own_pixels(workbench):
    small, zoomed = imported(workbench, {"small": figure(40), "zoomed": figure(64)})

    status, answer = post_json(
        workbench.base, "/assets/picture/measure", {"library_ids": [zoomed["id"], small["id"]]}
    )

    assert status == 200, answer
    heights = [(p["label"], p["height"], p["canvas_height"]) for p in answer["pictures"]]
    assert heights == [("zoomed", 64, 96), ("small", 40, 96)]
    assert answer["pictures"][0]["top"] == 90 - 64
    assert answer["character"] is None


def test_the_catalog_character_a_picture_is_of_is_named_with_its_standing_height(workbench):
    (portrait,) = imported(workbench, {"fox": figure(50)})
    status, saved = post_json(
        workbench.base,
        "/catalog/characters/save",
        {
            "name": "Fox",
            "standing_height": 48,
            "portrait": {"kind": "library", "ref": portrait["id"]},
        },
    )
    assert status == 200, saved

    _, answer = post_json(
        workbench.base, "/assets/picture/measure", {"library_ids": [portrait["id"]]}
    )

    assert answer["character"]["name"] == "Fox" and answer["character"]["standing"] == 48


def test_pictures_are_matched_to_a_height_on_their_own_canvas_and_kept_as_new(workbench):
    zoomed, same = imported(workbench, {"zoomed": figure(64), "same": figure(40)})

    status, answer = post_json(
        workbench.base,
        "/assets/picture/match",
        {"library_ids": [zoomed["id"], same["id"]], "target": 40, "keep": "new"},
    )

    assert status == 200, answer
    assert answer["same"] == [same["id"]]
    (made,) = answer["made"]
    new = row_of(workbench, made["id"])
    found = measure(pixels(new["file"]))
    assert (new["width"], new["height"]) == (96, 96)
    assert found.height == 40 and found.foot == 89
    (parent,) = lineage_of(workbench, made["id"])["parents"]
    assert parent["node"]["id"] == zoomed["id"]
    assert parent["detail"] == "matched to 40 px tall (×0.62)"


def test_a_picture_with_nothing_in_it_refuses_the_whole_match(workbench):
    figure_row, empty = imported(
        workbench, {"one": figure(64), "empty": Image.new("RGBA", (32, 32))}
    )

    status, refused = post_json(
        workbench.base,
        "/assets/picture/match",
        {"library_ids": [figure_row["id"], empty["id"]], "target": 40},
    )

    assert status == 400 and refused["code"] == "picture.no_character"
    assert refused["params"]["name"] == "empty"


def test_the_edit_page_lays_the_match_on_before_the_crop(workbench):
    (zoomed,) = imported(workbench, {"zoomed": figure(64)})
    opened = open_editor(workbench, zoomed["id"])
    save_in_editor(workbench, figure(64))
    body = {
        "library_id": zoomed["id"],
        "set": opened["set"],
        "keep": "new",
        "match": {"target": 32, "anchor": "feet", "resample": "nearest"},
        "crop": {"op": "crop", "x": 0, "y": 48, "w": 96, "h": 48},
    }

    status, made = post_json(workbench.base, "/assets/picture/edit/keep", body)

    assert status == 200, made
    new = row_of(workbench, made["id"])
    found = measure(pixels(new["file"]))
    assert (new["width"], new["height"]) == (96, 48)
    assert found.height == 32 and found.foot == 89 - 48
    (parent,) = lineage_of(workbench, made["id"])["parents"]
    assert parent["detail"] == "edited by hand, matched to 32 px tall (×0.50), cropped to 96 × 48"
