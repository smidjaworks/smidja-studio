"""A picture's page (GET /assets/picture/{id}/page.json, POST /assets/picture/side): its edits apart
from its sides, and the take chosen of each side: one a side, the picture its own where it faces,
gone with what it names."""

from __future__ import annotations

from conftest import MediaComfyClient, get_json, post_json, render
from make.test_frame_edit import _edit
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img

from gallery.test_picture_match import figure, imported


def three(workbench) -> list[str]:
    pictures = {
        name: figure(height) for name, height in (("fox", 40), ("behind", 44), ("other", 48))
    }
    return [row["id"] for row in imported(workbench, pictures)]


def choose(workbench, picture: str, side: str, take: str | None) -> tuple[int, dict]:
    body = {"library_id": picture, "side": side, "take": take}
    return post_json(workbench.base, "/assets/picture/side", body)


def page_of(workbench, picture: str) -> dict:
    return get_json(workbench.base, f"/assets/picture/{picture}/page.json")


def sides_of(workbench, picture: str) -> dict[str, str]:
    sides = page_of(workbench, picture)["sides"]
    return {side: takes["chosen"] for side, takes in sides.items() if takes["chosen"]}


def test_a_side_keeps_the_one_take_chosen_last(workbench):
    fox, behind, other = three(workbench)
    assert sides_of(workbench, fox) == {}

    assert choose(workbench, fox, "back", behind) == (200, {"sides": {"back": behind}})
    choose(workbench, fox, "back", other)
    choose(workbench, fox, "left", behind)

    assert sides_of(workbench, fox) == {"back": other, "left": behind}
    assert choose(workbench, fox, "back", None)[1] == {"sides": {"left": behind}}
    assert sides_of(workbench, behind) == {}


def test_a_picture_faces_one_side_and_no_take_stands_in_for_it(workbench):
    fox, behind, _other = three(workbench)
    choose(workbench, fox, "front", fox)
    choose(workbench, fox, "right", fox)
    assert sides_of(workbench, fox) == {"right": fox}

    status, refused = choose(workbench, fox, "right", behind)

    assert (status, refused["code"]) == (400, "picture.side_is_its_own")
    assert sides_of(workbench, fox) == {"right": fox}


def test_a_take_removed_for_good_leaves_its_side_empty(workbench):
    fox, behind, _other = three(workbench)
    choose(workbench, fox, "back", behind)

    status, _ = post_json(workbench.base, "/assets/remove", {"ids": [behind]})

    assert status == 200
    assert sides_of(workbench, fox) == {}


def test_an_unknown_picture_take_or_side_is_refused(workbench):
    fox, *_ = three(workbench)
    assert choose(workbench, "nope", "back", fox)[1]["code"] == "library.missing"
    assert choose(workbench, fox, "back", "nope")[1]["code"] == "library.missing"
    assert choose(workbench, fox, "above", None)[0] in (400, 422)


def test_edits_stand_apart_from_sides_and_lead_back_to_what_they_are_of(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = _img2img(workbench, tmp_path)

    def made(instruction: str, tags: list[str]) -> str:
        done = _edit(
            workbench, workflow=ref, images=[first["id"]], instruction=instruction, tags=tags
        )
        render_id = done["result"]["run_image_ids"][0]
        rows = get_json(workbench.base, "/assets.json?rows=full&limit=500")["entries"]
        return next(row["id"] for row in rows if row["render_id"] == render_id)

    red = made("in red", ["edit"])
    blue = made("in blue", ["edit"])
    back = made("seen from behind", ["rotate", "back"])
    above = made("seen from above", ["rotate", "other"])
    rows = get_json(workbench.base, "/assets.json?rows=full&limit=500")["entries"]
    source = next(row["id"] for row in rows if row["render_id"] == first["id"])

    page = page_of(workbench, source)

    assert page["source"] is None
    assert [row["id"] for row in page["edits"]] == [red, blue]
    assert [row["id"] for row in page["others"]] == [above]
    assert {
        side: [row["id"] for row in takes["takes"]] for side, takes in page["sides"].items()
    } == {"back": [back]}
    # An edit's page shows its family; a side's is its own picture.
    of_red = page_of(workbench, red)
    assert of_red["source"]["id"] == source
    assert [row["id"] for row in of_red["edits"]] == [red, blue]
    of_back = page_of(workbench, back)
    assert (of_back["source"], of_back["edits"], of_back["sides"]) == (None, [], {})


def test_a_take_of_another_side_chosen_for_this_one_stands_with_its_takes(workbench):
    fox, behind, _other = three(workbench)
    choose(workbench, fox, "left", behind)
    choose(workbench, fox, "front", fox)

    sides = page_of(workbench, fox)["sides"]

    assert [row["id"] for row in sides["left"]["takes"]] == [behind]
    assert sides["front"] == {"chosen": fox, "takes": []}


def test_the_clips_of_its_moves_stand_by_move_and_not_among_its_edits(workbench, tmp_path):
    first = render(workbench)[0]
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient

    def clip(tags: list[str]) -> str:
        done = _edit(
            workbench,
            workflow="project:MiniMax_H3.json",
            images=[first["id"]],
            instruction="moves",
            tags=tags,
        )
        return done["result"]["run_image_ids"][0]

    walks = [clip(["moves", "walk"]), clip(["moves", "walk"])]
    clip(["moves", "not a move of the game"])
    clip(["walk"])
    rows = get_json(workbench.base, "/assets.json?rows=full&limit=500")["entries"]
    source = next(row["id"] for row in rows if row["render_id"] == first["id"])

    page = page_of(workbench, source)

    moves = {name: [row["render_id"] for row in takes] for name, takes in page["moves"].items()}
    assert moves == {"walk": walks}
    assert page["edits"] == []


def test_every_row_of_the_page_says_its_kind_and_whether_its_file_is_there(workbench):
    fox, behind, _other = three(workbench)
    choose(workbench, fox, "back", behind)

    page = page_of(workbench, fox)
    rows = [page["picture"], *page["sides"]["back"]["takes"]]

    assert all(row["kind"] == "still" and row["exists"] is True for row in rows)
