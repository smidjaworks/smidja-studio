"""A level's budget: what it loads in memory, biggest first, and a sheet packed far bigger than it is drawn."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import get_json, post_json
from e2e.catalog.test_catalog_sheets import built
from PIL import Image


def test_the_budget_counts_each_picture_once_and_says_what_a_smaller_sheet_would_take(workbench):
    goblin, _ = built(workbench)
    slot = next(
        a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == goblin and a["sheet_ref"]
    )
    entries = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    # The sheet as a 640 px figure in a 1280 x 640 sheet, and a 480 x 270 sky.
    atlas_file = Path(entries[slot["sheet_ref"]]["manifest_file"])
    atlas = json.loads(atlas_file.read_text(encoding="utf-8"))
    atlas["sheet"].update(width=1280, height=640)
    for frame in atlas["frames"]:
        frame.update(w=640, h=640)
        frame["source"].update(w=640, h=640)
    atlas_file.write_text(json.dumps(atlas), encoding="utf-8")
    sky = next(e for e in entries.values() if e["kind"] != "sheet")
    Image.new("RGB", (480, 270)).save(sky["file"], "GIF")

    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area = made["area_id"]
    post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {
            "area_id": area,
            "name": "sky",
            "type": "skybox",
            "source": {"kind": "library", "ref": sky["id"]},
        },
    )
    post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "sprites": [
                {"animation_id": slot["id"], "x": 100, "y": 300},
                {"animation_id": slot["id"], "name": "imp 2", "x": 200, "y": 300},
            ],
        },
    )

    budget = get_json(workbench.base, f"/levels/budget.json?area={area}")
    assert budget["budget_mb"] == 32
    sheet, picture = budget["items"]
    assert (
        sheet["kind"] == "sheet"
        and sheet["bytes"] == 1280 * 640 * 4
        and sheet["uses"] == ["Moss Imp", "imp 2"]
    )
    # Drawn 48 px tall from a 640 px frame: packed at 2x that, 96 px, it would take a fraction.
    assert sheet["drawn_h"] == 48 and sheet["smaller"] == 192 * 96 * 4
    assert picture == {
        **picture,
        "kind": "background",
        "w": 480,
        "h": 270,
        "bytes": 480 * 270 * 4,
        "smaller": None,
    }
    assert (
        budget["total"] == sheet["bytes"] + picture["bytes"]
        and budget["left"] == 32 * 1024 * 1024 - budget["total"]
    )

    status, saved = post_json(workbench.base, "/levels/save", {"area_id": area, "budget_mb": 2})
    assert status == 200 and saved["budget_mb"] == 2
    assert get_json(workbench.base, f"/levels/budget.json?area={area}")["left"] < 0
    status, refused = post_json(workbench.base, "/levels/save", {"area_id": area, "budget_mb": 0})
    assert (status, refused["code"]) == (400, "catalog.out_of_range")
    assert refused["params"]["field"] == "budget_mb"

    # A prop's picture counts once, however many props show it.
    post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "props": [
                {"picture": sky["id"], "name": "rock", "x": 10, "y": 300},
                {"picture": sky["id"], "name": "rock 2", "x": 90, "y": 300, "scale": 0.5},
            ],
        },
    )
    props = [
        i
        for i in get_json(workbench.base, f"/levels/budget.json?area={area}")["items"]
        if i["kind"] == "prop"
    ]
    assert (
        len(props) == 1
        and props[0]["uses"] == ["rock", "rock 2"]
        and props[0]["bytes"] == 480 * 270 * 4
    )
