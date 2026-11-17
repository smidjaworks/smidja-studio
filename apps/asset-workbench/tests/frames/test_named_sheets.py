"""A sheet of its own name, started from a set: listed, opened, packed under its name."""

from __future__ import annotations

from urllib.parse import quote

from conftest import get_json, post_json, raw_status, render


def test_a_sheet_started_from_a_set_packs_under_its_own_name(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200

    status, started = post_json(
        workbench.base, "/build/sheets/new", {"name": "forest", "set": "deer-walk"}
    )

    assert status == 200 and started["sheet"] == "forest" and started["active"] == "deer-walk"
    rows = {row["name"]: row for row in started["sheets"]}
    assert rows["forest"]["packed"] is False and rows["forest"]["set"] == "deer-walk"
    assert rows["deer-walk"]["packed"] is True and rows["deer-walk"]["frames"] == 3
    assert get_json(workbench.base, "/build/state.json")["sheet"] == "forest"
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    sheets = workbench.project / "out" / "sheets"
    assert (sheets / "forest.png").is_file() and (sheets / "deer-walk.png").is_file()

    # Opening the set from elsewhere opens it on its own sheet again.
    post_json(workbench.base, "/build/frames/open", {"name": "deer-walk"})
    assert get_json(workbench.base, "/build/state.json")["sheet"] is None
    status, opened = post_json(workbench.base, "/build/sheets/open", {"name": "forest"})
    assert status == 200 and opened["sheet"] == "forest"
    listed = {
        row["name"]: row["packed"] for row in get_json(workbench.base, "/build/sheets")["sheets"]
    }
    assert listed == {"deer-walk": True, "forest": True}


def test_a_sheet_name_taken_or_unknown_is_refused(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    post_json(workbench.base, "/build/sheets/new", {"name": "forest", "set": "deer-walk"})

    status, body = post_json(
        workbench.base, "/build/sheets/new", {"name": "forest", "set": "deer-walk"}
    )
    assert status == 409 and body["code"] == "sheet.exists"
    status, body = post_json(workbench.base, "/build/sheets/open", {"name": "nope"})
    assert status == 404 and body["code"] == "sheet.no_such"


def test_the_frame_sets_overview_lists_each_sheet_and_shows_its_picture(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    post_json(workbench.base, "/build/sheets/new", {"name": "forest", "set": "deer-walk"})

    (project,) = get_json(workbench.base, "/framesets/overview.json")["projects"]
    rows = {row["name"]: row for row in project["sheets"]}
    assert rows["deer-walk"]["packed"] is True and rows["forest"]["packed"] is False
    assert rows["forest"]["set"] == "deer-walk"

    at = quote(project["path"])
    assert (
        raw_status(workbench.base, f"/framesets/sheet/thumb?project={at}&name=deer-walk&w=64")
        == 200
    )
    assert raw_status(workbench.base, f"/framesets/sheet/thumb?project={at}&name=forest") == 404
