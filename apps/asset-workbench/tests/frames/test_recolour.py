"""Recolour over HTTP: a set's colour groups, the game's looks, and a look laid on sets."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import get_json, post_json, put_json, save_animation
from PIL import Image

from sprite_workbench import anchors

RED, DARK_RED, BLUE, GREY = (200, 40, 44), (120, 24, 28), (40, 70, 170), (128, 128, 130)


def drawn(seed: int) -> Image.Image:
    """A red block in two shades, a blue band and a grey dot on a see-through ground."""
    image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for x in range(2, 14):
        for y in range(2, 8):
            image.putpixel((x, y), (*(RED if (x + seed) % 3 else DARK_RED), 255))
        for y in range(8, 12):
            image.putpixel((x, y), (*BLUE, 255))
    image.putpixel((4, 13), (*GREY, 255))
    return image


def import_set(workbench, tmp_path: Path, name: str, count: int = 3) -> dict:
    folder = tmp_path / f"src-{name}"
    folder.mkdir()
    for index in range(count):
        drawn(index).save(folder / f"frame_{index:03d}.png")
    status, built = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": name},
    )
    assert status == 200, built
    return built


def frame_of(workbench, name: str, index: int = 0) -> Image.Image:
    held = next(
        s for s in get_json(workbench.base, "/build/frames/sets")["sets"] if s["name"] == name
    )
    files = sorted(Path(held["path"]).glob("*.png"))
    return Image.open(files[index]).convert("RGBA")


def group_of(table, colour):
    wanted = "#{:02x}{:02x}{:02x}".format(*colour)
    return next(g for g in table["groups"] if wanted in [s["colour"] for s in g["shades"]])


def found_table(workbench) -> dict:
    status, found = post_json(workbench.base, "/build/recolour/groups/find", {})
    assert status == 200, found
    return found["table"]


def green_look(table, name="green") -> dict:
    return {"name": name, "groups": {group_of(table, RED)["id"]: {"hue": 120}}, "table": table}


def is_green(pixel) -> bool:
    r, g, b, a = pixel
    return a == 255 and g > r and g > b


# ---- groups ----


def test_the_groups_are_null_until_found_then_kept(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    assert get_json(workbench.base, "/build/recolour/groups.json") == {"set": "fox", "table": None}

    table = found_table(workbench)

    assert table["frames"] == 3 and len(table["groups"]) == 3
    assert group_of(table, RED)["id"] == group_of(table, DARK_RED)["id"]
    assert group_of(table, RED)["tone"] == "red" and group_of(table, GREY)["tone"] == "grey"
    assert get_json(workbench.base, "/build/recolour/groups.json")["table"] == table


def test_a_name_and_a_lock_are_kept_with_the_set_and_outlive_finding_again(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    table = found_table(workbench)
    group_of(table, RED).update(name="robe", locked=True)

    status, kept = put_json(workbench.base, "/build/recolour/groups", {"table": table})

    assert status == 200 and group_of(kept["table"], RED)["name"] == "robe"
    again = found_table(workbench)
    assert group_of(again, RED)["name"] == "robe" and group_of(again, RED)["locked"] is True


def test_a_table_that_does_not_read_is_refused_with_a_code(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    status, refused = put_json(
        workbench.base, "/build/recolour/groups", {"table": {"groups": [{"id": "robe"}]}}
    )
    assert status == 400 and refused["code"] == "recolour.table_invalid"
    assert "id must look like g1" in refused["params"]["reason"]


def test_the_routes_refuse_until_a_set_is_open(workbench):
    status, refused = post_json(workbench.base, "/build/recolour/groups/find", {})
    assert status == 409 and refused["code"] == "frameset.none_open"


# ---- looks ----


def test_a_look_is_kept_with_the_game_replaced_by_name_and_forgotten(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    table = found_table(workbench)

    status, kept = post_json(workbench.base, "/build/recolour/looks", green_look(table))
    assert status == 200 and kept["look"]["set"] == "fox"
    blue = {**green_look(table), "groups": {group_of(table, RED)["id"]: {"hue": -120}}}
    assert post_json(workbench.base, "/build/recolour/looks", blue)[0] == 200

    looks = get_json(workbench.base, "/build/recolour/looks.json")["looks"]
    assert [look["name"] for look in looks] == ["green"]
    assert looks[0]["groups"][group_of(table, RED)["id"]] == {"hue": -120.0}
    file = Path(workbench.project) / ".asset-workbench" / "recolours.json"
    assert [look["name"] for look in json.loads(file.read_text(encoding="utf-8"))["looks"]] == [
        "green"
    ]

    status, gone = post_json(workbench.base, "/build/recolour/looks/green", {}, method="DELETE")
    assert status == 200 and gone["looks"] == []
    status, refused = post_json(workbench.base, "/build/recolour/looks/green", {}, method="DELETE")
    assert status == 404 and refused["code"] == "recolour.no_look"


def test_a_set_made_from_the_same_source_is_offered_the_look_and_another_is_not(
    workbench, tmp_path
):
    import_set(workbench, tmp_path, "fox")
    post_json(workbench.base, "/build/recolour/looks", green_look(found_table(workbench)))
    assert post_json(workbench.base, "/build/frames/mirror", {"name": "fox-left"})[0] == 200

    assert [l["name"] for l in get_json(workbench.base, "/build/recolour/looks.json")["looks"]] == [
        "green"
    ]

    import_set(workbench, tmp_path, "deer")
    assert get_json(workbench.base, "/build/recolour/looks.json") == {"set": "deer", "looks": []}


@pytest.mark.parametrize(
    "change, code",
    [
        ({"name": "  "}, "recolour.look_name"),
        ({"groups": {"g1": {"hue": 999}}}, "recolour.look_invalid"),
        ({"groups": {"g42": {"hue": 9}}}, "recolour.look_invalid"),
        ({"table": {"groups": 3}}, "recolour.table_invalid"),
    ],
)
def test_a_look_that_does_not_read_is_refused(workbench, tmp_path, change, code):
    import_set(workbench, tmp_path, "fox")
    look = {**green_look(found_table(workbench)), **change}
    status, refused = post_json(workbench.base, "/build/recolour/looks", look)
    assert status == 400 and refused["code"] == code
    assert get_json(workbench.base, "/build/recolour/looks.json")["looks"] == []


# ---- derive ----


def test_derive_recolour_makes_a_linked_set_changed_only_in_the_moved_group(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    table = found_table(workbench)
    before = frame_of(workbench, "fox")

    status, built = post_json(
        workbench.base, "/build/frames/derive", {"op": "recolour", "recolour": green_look(table)}
    )

    assert status == 200, built
    assert built["name"] == "fox-green" and len(built["frames"]) == 3
    assert built["source"]["kind"] == "recolour" and built["source"]["set"] == "fox"
    assert built["source"]["look"] == "green" and built["source"]["recolour"]["table"] == table
    sets = get_json(workbench.base, "/build/frames/sets")
    assert sets["active"] == "fox-green"
    assert next(s for s in sets["sets"] if s["name"] == "fox-green")["from"] == "fox"
    after = frame_of(workbench, "fox-green")
    assert frame_of(workbench, "fox").tobytes() == before.tobytes()
    for x in range(16):
        for y in range(16):
            was, now = before.getpixel((x, y)), after.getpixel((x, y))
            if was[:3] in (RED, DARK_RED) and was[3]:
                assert is_green(now), (x, y, now)
            else:
                assert now == was, (x, y)
    kinds = [e["kind"] for e in get_json(workbench.base, "/events.json")["events"]]
    assert kinds[0] == "built"
    history = get_json(workbench.base, "/build/frames/sets")
    assert {s["name"] for s in history["sets"]} == {"fox", "fox-green"}


def test_a_recoloured_pick_keeps_its_anchors_on_the_frames_they_were_on(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    status, picked = post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})
    assert status == 200, picked
    marks = {"frame_002": {"pivot": [8, 11]}}
    anchors.write(Path(picked["output"]), {"version": 1, "points": [], "frames": marks})

    status, made = post_json(
        workbench.base,
        "/build/recolour/sets",
        {"look": green_look(found_table(workbench)), "sets": ["fox"]},
    )

    assert status == 200, made
    held = get_json(workbench.base, "/build/frames/sets")["sets"]
    folder = next(Path(s["path"]) for s in held if s["name"] == "fox-green")
    assert anchors.read(folder)["frames"] == {"frame_001": {"pivot": [8, 11]}}


def test_a_second_recolour_by_the_same_look_takes_the_next_free_name(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    look = green_look(found_table(workbench))
    body = {"look": look, "sets": ["fox"]}
    assert post_json(workbench.base, "/build/recolour/sets", body)[1]["sets"][0]["name"] == (
        "fox-green"
    )
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})
    assert post_json(workbench.base, "/build/recolour/sets", body)[1]["sets"][0]["name"] == (
        "fox-green-2"
    )


def test_derive_recolour_without_a_look_is_refused(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    status, refused = post_json(workbench.base, "/build/frames/derive", {"op": "recolour"})
    assert status == 400 and refused["code"] == "edit.op_needs"


# ---- several sets, the plan ----


def test_the_plan_lists_the_sets_made_from_the_same_source(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    post_json(workbench.base, "/build/frames/mirror", {"name": "fox-left"})
    import_set(workbench, tmp_path, "deer")
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})

    plan = get_json(workbench.base, "/build/recolour/plan.json")

    assert plan["set"] == "fox" and plan["character"] is None and plan["looks"] == []
    assert plan["sets"] == [
        {"name": "fox", "count": 3, "sheet": False},
        {"name": "fox-left", "count": 3, "sheet": False},
    ]


def test_a_look_is_laid_on_every_chosen_set_and_kept(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    post_json(workbench.base, "/build/frames/mirror", {"name": "fox-left"})
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})
    look = green_look(found_table(workbench))

    status, made = post_json(
        workbench.base, "/build/recolour/sets", {"look": look, "sets": ["fox", "fox-left"]}
    )

    assert status == 200, made
    assert [(s["source"], s["name"], s["frames"]) for s in made["sets"]] == [
        ("fox", "fox-green", 3),
        ("fox-left", "fox-left-green", 3),
    ]
    assert made["opened"] == "fox-green" and made["variant"] is None
    assert made["look"]["name"] == "green"
    # The mirrored set never found its groups: the look's own table sorted its pixels.
    mirrored = frame_of(workbench, "fox-left-green")
    assert is_green(mirrored.getpixel((12, 3))) and mirrored.getpixel((12, 9)) == (*BLUE, 255)
    assert [l["name"] for l in get_json(workbench.base, "/build/recolour/looks.json")["looks"]] == [
        "green"
    ]


def test_the_first_set_must_be_the_open_one_and_every_set_must_be_there(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    look = green_look(found_table(workbench))
    import_set(workbench, tmp_path, "deer")

    status, refused = post_json(
        workbench.base, "/build/recolour/sets", {"look": look, "sets": ["fox"]}
    )
    assert status == 409 and refused["code"] == "recolour.not_the_open_set"
    status, refused = post_json(
        workbench.base, "/build/recolour/sets", {"look": look, "sets": ["deer", "nope"]}
    )
    assert status == 404 and refused["code"] == "frameset.missing"
    assert {s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]} == {
        "fox",
        "deer",
    }


# ---- pack each new set as its source's was ----


def test_pack_after_replays_the_source_sheet_and_its_animations(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    assert (
        post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3, "padding": 1})[
            0
        ]
        == 200
    )
    assert save_animation(workbench.base, name="walk")[0] == 200
    look = green_look(found_table(workbench))
    assert get_json(workbench.base, "/build/recolour/plan.json")["sets"][0]["sheet"] is True

    status, made = post_json(
        workbench.base, "/build/recolour/sets", {"look": look, "sets": ["fox"], "pack": True}
    )

    assert status == 200, made
    only = made["sets"][0]
    assert only["sheet"].endswith("fox-green.png") and only["animations"] == ["walk"]
    atlas = json.loads(Path(only["sheet"]).with_suffix(".json").read_text(encoding="utf-8"))
    source = json.loads(Path(only["sheet"]).with_name("fox.json").read_text(encoding="utf-8"))
    assert atlas["sheet"]["columns"] == 3 and atlas["settings"]["padding"] == 1
    assert [(a["name"], a["frames"], a["durations"]) for a in atlas["animations"]] == [
        (a["name"], a["frames"], a["durations"]) for a in source["animations"]
    ]
    sheet = Image.open(only["sheet"]).convert("RGBA")
    assert is_green(sheet.getpixel((3, 3)))


def test_pack_after_replaces_without_asking_when_told_to(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    grid = {"mode": "grid", "columns": 3, "padding": 1}
    assert post_json(workbench.base, "/build/pack/save", grid)[0] == 200
    assert save_animation(workbench.base, name="walk")[0] == 200
    body = {"look": green_look(found_table(workbench)), "sets": ["fox"], "pack": True}

    status, made = post_json(
        workbench.base, "/build/recolour/sets", body, headers={"X-Overwrite": "1"}
    )

    assert status == 200, made
    assert made["sets"][0]["sheet"].endswith("fox-green.png")
    assert made["sets"][0]["animations"] == ["walk"]


def test_pack_after_leaves_a_set_without_a_sheet_unpacked(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    look = green_look(found_table(workbench))
    status, made = post_json(
        workbench.base, "/build/recolour/sets", {"look": look, "sets": ["fox"], "pack": True}
    )
    assert (
        status == 200 and made["sets"][0]["sheet"] is None and made["sets"][0]["animations"] == []
    )


# ---- the catalog variant ----


def character_on(workbench, sets: dict[str, str]) -> tuple[str, dict[str, str]]:
    """A character with a slot per ``{animation type name: set}``."""
    types = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    status, saved = post_json(workbench.base, "/catalog/characters/save", {"name": "Fox"})
    assert status == 200, saved
    for anim, name in sets.items():
        status, slot = post_json(
            workbench.base,
            "/catalog/animations/save",
            {
                "character_id": saved["id"],
                "anim_type_id": types[anim],
                "status": "approved",
                "fps": 8,
                "source": {"kind": "frameset", "ref": name, "project": str(workbench.project)},
            },
        )
        assert status == 200, slot
    return saved["id"], types


def test_a_variant_of_the_character_points_at_the_new_sets(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    post_json(workbench.base, "/build/frames/mirror", {"name": "fox-left"})
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})
    fox, types = character_on(workbench, {"idle": "fox", "walk": "fox-left", "attack": "deer"})
    look = green_look(found_table(workbench))
    assert get_json(workbench.base, "/build/recolour/plan.json")["character"] == {
        "id": fox,
        "name": "Fox",
    }

    status, made = post_json(
        workbench.base,
        "/build/recolour/sets",
        {"look": look, "sets": ["fox", "fox-left"], "variant": True},
    )

    assert status == 200, made
    variant = made["variant"]
    assert variant["name"] == "green" and variant["variant_of"] == fox
    catalog = get_json(workbench.base, "/catalog.json")
    held = next(c for c in catalog["characters"] if c["id"] == variant["id"])
    assert held["variant_of"] == fox
    slots = {
        a["anim_type_id"]: a for a in catalog["animations"] if a["character_id"] == variant["id"]
    }
    assert set(slots) == {types["idle"], types["walk"]}  # attack's set was not recoloured
    assert slots[types["idle"]]["source"]["ref"] == "fox-green"
    assert slots[types["walk"]]["source"]["ref"] == "fox-left-green"
    assert slots[types["idle"]]["status"] == "in_progress" and slots[types["idle"]]["fps"] == 8
    # The original's slots are as they were.
    original = {
        a["anim_type_id"]: a["source"]["ref"]
        for a in catalog["animations"]
        if a["character_id"] == fox
    }
    assert original == {types["idle"]: "fox", types["walk"]: "fox-left", types["attack"]: "deer"}


def test_a_variant_made_again_for_the_same_look_is_the_same_character(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    fox, types = character_on(workbench, {"idle": "fox"})
    body = {"look": green_look(found_table(workbench)), "sets": ["fox"], "variant": True}
    first = post_json(workbench.base, "/build/recolour/sets", body)[1]["variant"]
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})

    second = post_json(workbench.base, "/build/recolour/sets", body)[1]["variant"]

    assert second["id"] == first["id"]
    catalog = get_json(workbench.base, "/catalog.json")
    assert [c["name"] for c in catalog["characters"] if c["variant_of"] == fox] == ["green"]
    slot = next(a for a in catalog["animations"] if a["character_id"] == first["id"])
    assert slot["source"]["ref"] == "fox-green-2"


def test_the_variant_s_slot_gets_the_sheet_packed_for_it(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    fox, types = character_on(workbench, {"idle": "fox"})
    body = {
        "look": green_look(found_table(workbench)),
        "sets": ["fox"],
        "variant": True,
        "pack": True,
    }

    status, made = post_json(workbench.base, "/build/recolour/sets", body)

    assert status == 200, made
    catalog = get_json(workbench.base, "/catalog.json")
    slot = next(a for a in catalog["animations"] if a["character_id"] == made["variant"]["id"])
    assert slot["sheet_ref"]
    entry = next(
        e
        for e in get_json(workbench.base, "/library.json")["entries"]
        if e["id"] == slot["sheet_ref"]
    )
    assert entry["kind"] == "sheet" and entry["provenance"]["set"] == "fox-green"


def test_no_variant_is_made_when_no_character_uses_the_sets(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    body = {"look": green_look(found_table(workbench)), "sets": ["fox"], "variant": True}
    status, made = post_json(workbench.base, "/build/recolour/sets", body)
    assert status == 200 and made["variant"] is None
    assert get_json(workbench.base, "/catalog.json")["characters"] == []
