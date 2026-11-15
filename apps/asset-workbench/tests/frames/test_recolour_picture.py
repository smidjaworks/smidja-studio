"""Recolour one picture over HTTP: its groups, its looks, and the new picture it makes."""

from __future__ import annotations

import base64
import io
import urllib.error
import urllib.parse
from pathlib import Path

import pytest
from conftest import get_json, post_json, render
from PIL import Image

RED, DARK_RED, BLUE, GREY = (200, 40, 44), (120, 24, 28), (40, 70, 170), (128, 128, 130)


def drawn(seed: int) -> Image.Image:
    """A red block in two shades, a blue band and a grey dot on a see-through ground (the
    frames test_recolour.py draws)."""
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


def is_green(pixel) -> bool:
    r, g, b, a = pixel
    return a == 255 and g > r and g > b


def png_of(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def kept_picture(workbench, name: str = "fox.png", image: Image.Image | None = None) -> dict:
    """A picture imported into the assets: its library entry."""
    data = base64.b64encode(png_of(image or drawn(0))).decode()
    status, answer = post_json(
        workbench.base, "/assets/import", {"files": [{"name": name, "data": data}], "tags": ["fox"]}
    )
    assert status == 200, answer
    return entry_of(workbench, answer["files"][0]["id"])


def entry_of(workbench, entry_id: str) -> dict:
    entries = get_json(workbench.base, "/library.json")["entries"]
    return next(e for e in entries if e["id"] == entry_id)


def groups_of(workbench, **picture) -> dict:
    query = urllib.parse.urlencode(picture)
    return get_json(workbench.base, f"/recolour/picture/groups.json?{query}")["table"]


def plan_of(workbench, **picture) -> dict:
    return get_json(
        workbench.base, f"/recolour/picture/plan.json?{urllib.parse.urlencode(picture)}"
    )


def green(table: dict) -> dict:
    return {"groups": {group_of(table, RED)["id"]: {"hue": 120}}, "table": table}


def recoloured(workbench, body: dict) -> dict:
    status, made = post_json(workbench.base, "/recolour/picture", body)
    assert status == 200, made
    return made


def pixels(file: str) -> Image.Image:
    return Image.open(file).convert("RGBA")


# ---- the plan and the groups ----


def test_a_picture_s_groups_are_found_as_a_set_s_are(workbench):
    fox = kept_picture(workbench)

    table = groups_of(workbench, library_id=fox["id"])

    assert table["frames"] == 1 and len(table["groups"]) == 3
    assert group_of(table, RED)["tone"] == "red" and group_of(table, BLUE)["tone"] == "blue"


def test_groups_changed_by_hand_are_answered_as_read(workbench):
    fox = kept_picture(workbench)
    table = groups_of(workbench, library_id=fox["id"])
    red, blue = group_of(table, RED), group_of(table, BLUE)
    joined = {**red, "name": "cloth", "shades": [*blue["shades"], *red["shades"]]}
    changed = {
        **table,
        "groups": [g for g in table["groups"] if g["id"] not in (red["id"], blue["id"])],
    }
    changed["groups"].append(joined)

    status, read = post_json(workbench.base, "/recolour/picture/groups", {"table": changed})

    assert status == 200, read
    cloth = group_of(read["table"], RED)
    assert cloth["name"] == "cloth" and cloth["count"] == red["count"] + blue["count"]
    lights = [shade["colour"] for shade in cloth["shades"]]
    assert lights.index("#78181c") < lights.index("#c8282c")
    status, refused = post_json(
        workbench.base, "/recolour/picture/groups", {"table": {"groups": 3}}
    )
    assert status == 400 and refused["code"] == "recolour.table_invalid"


def test_the_plan_says_the_picture_and_nothing_more_for_a_loose_one(workbench):
    fox = kept_picture(workbench)

    plan = plan_of(workbench, library_id=fox["id"])

    assert plan == {
        "picture": {"label": "fox", "width": 16, "height": 16},
        "looks": [],
        "character": None,
        "sets": [],
    }


def test_one_picture_is_named_and_it_is_a_picture(workbench):
    fox = kept_picture(workbench)
    for query in ("", f"library_id={fox['id']}&render_id=x"):
        with pytest.raises(urllib.error.HTTPError) as refused:
            get_json(workbench.base, f"/recolour/picture/plan.json?{query}")
        assert refused.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as missing:
        plan_of(workbench, library_id="nope")
    assert missing.value.code == 404


# ---- the new picture ----


def test_the_pixels_change_by_the_look_and_the_source_is_untouched(workbench):
    fox = kept_picture(workbench)
    before = Path(fox["file"]).read_bytes()
    table = groups_of(workbench, library_id=fox["id"])

    made = recoloured(workbench, {"library_id": fox["id"], **green(table)})

    assert made["look"] == "recoloured" and made["sets"] == [] and made["variant"] is None
    new = entry_of(workbench, made["picture"]["id"])
    assert new["id"] != fox["id"] and new["kind"] == "still"
    assert new["label"] == "fox · recoloured" and new["tags"] == ["fox", "recolour"]
    after = pixels(new["file"])
    assert is_green(after.getpixel((3, 3))) and after.getpixel((3, 9)) == (*BLUE, 255)
    assert after.getpixel((0, 0))[3] == 0
    assert Path(fox["file"]).read_bytes() == before
    assert pixels(fox["file"]).getpixel((3, 3))[0] > 100


def test_the_new_picture_leads_back_to_the_one_it_was_made_from(workbench):
    fox = kept_picture(workbench)
    table = groups_of(workbench, library_id=fox["id"])

    made = recoloured(workbench, {"library_id": fox["id"], "name": "forest", **green(table)})

    assert made["picture"]["label"] == "fox · forest"
    new = made["picture"]["id"]
    item = get_json(workbench.base, f"/lineage.json?kind=library&id={new}")["item"]
    (parent,) = item["parents"]
    assert parent["node"]["id"] == fox["id"] and parent["role"] == "recoloured from"
    assert parent["op"] == "recolour" and parent["detail"] == "forest"
    source = get_json(workbench.base, f"/lineage.json?kind=library&id={fox['id']}")["item"]
    assert [child["node"]["id"] for child in source["children"]] == [new]


def test_the_same_recolour_made_again_is_the_picture_there_already(workbench):
    fox = kept_picture(workbench)
    body = {"library_id": fox["id"], **green(groups_of(workbench, library_id=fox["id"]))}

    first = recoloured(workbench, body)
    again = recoloured(workbench, body)

    assert again["picture"]["id"] == first["picture"]["id"]


def test_a_look_that_moves_nothing_and_a_locked_group_are_refused(workbench):
    fox = kept_picture(workbench)
    table = groups_of(workbench, library_id=fox["id"])
    still = {"library_id": fox["id"], "groups": {}, "table": table}
    status, refused = post_json(workbench.base, "/recolour/picture", still)
    assert status == 400 and refused["code"] == "recolour.nothing_moves"

    group_of(table, RED)["locked"] = True
    status, refused = post_json(
        workbench.base, "/recolour/picture", {"library_id": fox["id"], **green(table)}
    )
    assert status == 400 and refused["code"] == "recolour.nothing_moves"
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_a_sheet_is_not_recoloured(workbench, tmp_path):
    import_set(workbench, tmp_path, "fox")
    status, packed = post_json(workbench.base, "/build/pack/save", {"mode": "grid"})
    assert status == 200, packed
    sheet = next(
        e for e in get_json(workbench.base, "/library.json")["entries"] if e["kind"] == "sheet"
    )

    with pytest.raises(urllib.error.HTTPError) as refused:
        plan_of(workbench, library_id=sheet["id"])

    assert refused.value.code == 400


def test_a_held_render_is_kept_first_and_then_recoloured(workbench):
    (image, *_) = render(workbench, count=1)
    drawn(0).save(image["file"])  # the fake render is one empty pixel
    table = groups_of(workbench, render_id=image["id"])

    made = recoloured(workbench, {"render_id": image["id"], **green(table)})

    item = get_json(workbench.base, f"/lineage.json?kind=library&id={made['picture']['id']}")[
        "item"
    ]
    (parent,) = item["parents"]
    kept = entry_of(workbench, parent["node"]["id"])
    assert kept["render_id"] == image["id"] and parent["role"] == "recoloured from"


# ---- looks ----


def test_a_look_kept_on_a_picture_is_offered_to_it_again_and_forgotten(workbench):
    fox = kept_picture(workbench)
    look = {"name": "forest", **green(groups_of(workbench, library_id=fox["id"]))}

    status, kept = post_json(
        workbench.base, "/recolour/picture/looks", {"library_id": fox["id"], **look}
    )

    assert status == 200 and kept["look"]["picture"] == "fox"
    assert kept["look"]["set"] == f"library:{fox['id']}"
    assert [each["name"] for each in plan_of(workbench, library_id=fox["id"])["looks"]] == [
        "forest"
    ]
    other = kept_picture(workbench, "deer.png", drawn(1))
    assert plan_of(workbench, library_id=other["id"])["looks"] == []

    status, left = post_json(
        workbench.base,
        f"/recolour/picture/looks/forest?library_id={fox['id']}",
        {},
        method="DELETE",
    )
    assert status == 200 and left == {"removed": "forest", "looks": []}


# ---- the character: its variant and its sets ----


def character_of(workbench, portrait: str, sets: dict[str, str]) -> str:
    """A character whose portrait is the library picture, with a slot per ``{type: set}``."""
    types = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    status, saved = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fox", "portrait": {"kind": "library", "ref": portrait}},
    )
    assert status == 200, saved
    for anim, name in sets.items():
        status, slot = post_json(
            workbench.base,
            "/catalog/animations/save",
            {
                "character_id": saved["id"],
                "anim_type_id": types[anim],
                "status": "approved",
                "source": {"kind": "frameset", "ref": name, "project": str(workbench.project)},
            },
        )
        assert status == 200, slot
    return saved["id"]


def test_the_plan_names_the_character_and_its_sets(workbench, tmp_path):
    fox = kept_picture(workbench)
    import_set(workbench, tmp_path, "fox-idle")
    character = character_of(workbench, fox["id"], {"idle": "fox-idle"})

    plan = plan_of(workbench, library_id=fox["id"])

    assert plan["character"] == {"id": character, "name": "Fox"}
    assert plan["sets"] == [{"name": "fox-idle", "count": 3, "sheet": False}]


def test_a_variant_takes_the_new_picture_as_its_portrait(workbench):
    fox = kept_picture(workbench)
    character = character_of(workbench, fox["id"], {})
    body = {"library_id": fox["id"], "name": "forest", "variant": True}

    made = recoloured(workbench, {**body, **green(groups_of(workbench, library_id=fox["id"]))})

    variant = made["variant"]
    assert variant["name"] == "Fox · forest" and variant["variant_of"] == character
    catalog = get_json(workbench.base, "/catalog.json")
    held = next(c for c in catalog["characters"] if c["id"] == variant["id"])
    assert held["portrait"]["ref"] == made["picture"]["id"]
    original = next(c for c in catalog["characters"] if c["id"] == character)
    assert original["portrait"]["ref"] == fox["id"]


def test_also_its_sets_lays_the_picture_s_look_on_them(workbench, tmp_path):
    fox = kept_picture(workbench)
    import_set(workbench, tmp_path, "fox-idle")
    character_of(workbench, fox["id"], {"idle": "fox-idle"})
    body = {"library_id": fox["id"], "name": "forest", "variant": True, "sets": True}

    made = recoloured(workbench, {**body, **green(groups_of(workbench, library_id=fox["id"]))})

    assert [(each["source"], each["name"]) for each in made["sets"]] == [
        ("fox-idle", "fox-idle-forest")
    ]
    assert is_green(frame_of(workbench, "fox-idle-forest").getpixel((3, 3)))
    assert frame_of(workbench, "fox-idle").getpixel((3, 3))[0] > 100
    # The set that was open stays open: nothing was opened from the assets.
    assert get_json(workbench.base, "/build/frames/sets")["active"] == "fox-idle"
    assert made["variant"]["slots"] and made["variant"]["name"] == "Fox · forest"


def test_no_variant_is_made_for_a_picture_no_character_shows(workbench):
    fox = kept_picture(workbench)
    body = {"library_id": fox["id"], "variant": True, "sets": True}

    made = recoloured(workbench, {**body, **green(groups_of(workbench, library_id=fox["id"]))})

    assert made["variant"] is None and made["sets"] == []
