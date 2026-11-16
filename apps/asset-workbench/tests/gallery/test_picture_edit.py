"""The edit page of one picture over HTTP (POST /assets/picture/edit, edit/keep, edit/close): the
picture opened as a working set of one frame, what the editor saved there kept as a new asset or
in its place (a crop laid on last), and the working set dropped, the set before opened again."""

from __future__ import annotations

from pathlib import Path

from conftest import get_json, make_folder, post_json
from PIL import Image

from gallery.test_picture_turn import BLUE, RED, kept_picture, lineage_of, pixels, row_of


def open_editor(workbench, library_id: str) -> dict:
    status, answer = post_json(workbench.base, "/assets/picture/edit", {"library_id": library_id})
    assert status == 200, answer
    return answer


def keep(workbench, body: dict) -> tuple[int, dict]:
    return post_json(workbench.base, "/assets/picture/edit/keep", body)


def save_in_editor(workbench, image: Image.Image) -> None:
    """What the editor's save leaves: the frame in the open set's cutouts."""
    output = Path(get_json(workbench.base, "/build/state.json")["stages"]["edit"]["output"])
    output.mkdir(parents=True, exist_ok=True)
    image.save(output / "0000.png")


def sets(workbench) -> dict:
    return get_json(workbench.base, "/build/frames/sets")


def test_the_picture_opens_as_a_set_of_one_frame_and_closing_opens_the_set_before(
    workbench, tmp_path
):
    make_folder(tmp_path / "pics", ["a.png", "b.png"])
    post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(tmp_path / "pics"), "name": "pics"},
    )
    fox = kept_picture(workbench)

    opened = open_editor(workbench, fox["id"])

    assert opened["set"].startswith("picture-") and opened["back"] == "pics"
    assert opened["label"] == "fox" and opened["kept"] is True
    assert sets(workbench)["active"] == opened["set"]
    assert get_json(workbench.base, "/build/state.json")["stages"]["edit"]["count"] == 1
    status, closed = post_json(
        workbench.base, "/assets/picture/edit/close", {"set": opened["set"], "back": "pics"}
    )
    assert status == 200 and closed["active"] == "pics"
    assert [s["name"] for s in sets(workbench)["sets"]] == ["pics"]


def test_what_the_editor_saved_is_kept_as_a_new_asset_with_the_crop_laid_on(workbench):
    fox = kept_picture(workbench)
    opened = open_editor(workbench, fox["id"])
    body = {"library_id": fox["id"], "set": opened["set"], "keep": "new"}
    status, refused = keep(workbench, body)
    assert status == 400 and refused["code"] == "picture.nothing_saved"

    save_in_editor(workbench, pixels(fox["file"]).transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    crop = {"op": "crop", "x": 0, "y": 0, "w": 2, "h": 2}
    status, made = keep(workbench, {**body, "crop": crop})

    assert status == 200, made
    new = row_of(workbench, made["id"])
    assert new["label"] == "fox · edited" and (new["width"], new["height"]) == (2, 2)
    assert pixels(new["file"]).getpixel((0, 1)) == BLUE
    (parent,) = lineage_of(workbench, made["id"])["parents"]
    assert parent["node"]["id"] == fox["id"] and parent["op"] == "edit"
    assert parent["detail"] == "edited by hand, cropped to 2 × 2"


def test_an_edit_replaces_the_picture_and_the_same_picture_is_refused(workbench):
    fox = kept_picture(workbench)
    opened = open_editor(workbench, fox["id"])
    body = {"library_id": fox["id"], "set": opened["set"], "keep": "replace"}
    save_in_editor(workbench, pixels(fox["file"]))
    status, refused = keep(workbench, body)
    assert status == 400 and refused["code"] == "picture.nothing_changes"

    save_in_editor(workbench, pixels(fox["file"]).transpose(Image.Transpose.FLIP_TOP_BOTTOM))
    status, made = keep(workbench, body)

    assert status == 200 and made["replaced"] is True and made["id"] == fox["id"]
    assert pixels(row_of(workbench, fox["id"])["file"]).getpixel((0, 1)) == RED
    assert row_of(workbench, made["before"])["state"] == "dropped"


def test_only_a_working_set_is_closed(workbench):
    status, refused = post_json(
        workbench.base, "/assets/picture/edit/close", {"set": "pics", "back": None}
    )
    assert status == 400 and refused["code"] == "picture.not_working_set"
