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


def test_a_sheet_saved_from_a_page_on_another_sheet_is_refused(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    post_json(workbench.base, "/build/sheets/new", {"name": "forest", "set": "deer-walk"})

    # Both sheets read the same frames: the name is what tells the pages apart.
    status, body = post_json(
        workbench.base, "/build/pack/save", {"mode": "grid", "sheet": "deer-walk"}
    )
    assert status == 409 and body["code"] == "conflict.stale"
    assert not (workbench.project / "out" / "sheets" / "forest.png").exists()


def test_a_set_made_or_removed_lets_go_of_the_open_sheet(workbench):
    base = workbench.base
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(base, "/build/frames/build", {"render_ids": ids, "name": "deer"})
    post_json(base, "/build/sheets/new", {"name": "deer-wide", "set": "deer"})
    assert post_json(base, "/build/frames/mirror", {"name": "deer-left"})[0] == 200
    now = get_json(base, "/build/state.json")
    assert (now["active"], now["sheet"]) == ("deer-left", None)

    post_json(base, "/build/sheets/new", {"name": "left-wide", "set": "deer-left"})
    assert post_json(base, "/build/frames/sets/deer-left", {}, method="DELETE")[0] == 200
    now = get_json(base, "/build/state.json")
    assert (now["active"], now["sheet"]) == ("deer", None)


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


def test_a_sheet_and_a_set_never_share_a_name(workbench):
    base = workbench.base
    ids = [image["id"] for image in render(workbench)[:2]]
    for name in ("deer", "fox"):
        post_json(base, "/build/frames/build", {"render_ids": ids, "name": name})

    status, body = post_json(base, "/build/sheets/new", {"name": "Fox", "set": "deer"})
    assert (status, body["code"], body["params"]) == (409, "sheet.set_exists", {"name": "fox"})

    assert post_json(base, "/build/sheets/new", {"name": "deer-8px", "set": "deer"})[0] == 200
    for path, asked in [
        ("/build/frames/build", {"render_ids": ids, "name": "deer-8px"}),
        ("/build/frames/mirror", {"name": "deer-8px"}),
        ("/build/frames/duplicate", {"name": "Deer-8px"}),
        ("/build/frames/sets/fox/rename", {"to": "deer-8px"}),
    ]:
        status, body = post_json(base, path, asked)
        assert (status, body["code"]) == (409, "frameset.sheet_exists"), (path, body)

    # A name the app makes up steps past the sheet's.
    size = {"op": "resize", "size": {"width": 8}, "into": "set"}
    first = post_json(base, "/build/frames/derive", size)[1]["name"]
    post_json(base, "/build/sheets/new", {"name": f"{first}-2", "set": "deer"})
    post_json(base, "/build/frames/open", {"name": "deer"})
    assert post_json(base, "/build/frames/derive", size)[1]["name"] == f"{first}-3"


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


def test_a_sets_thumbnail_without_a_version_is_of_its_current_one(workbench):
    # Every place works on the current version (ADR 0004); the set's tile and band show it too.
    import io

    from conftest import get_bytes
    from PIL import Image

    source = workbench.project / "colours"
    source.mkdir()
    for at, colour in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255)]):
        Image.new("RGB", (32, 32), colour).save(source / f"f_{at}.png")
    made = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(source), "name": "colours"},
    )
    assert made[0] == 200, made
    assert post_json(workbench.base, "/build/pick/save", {"indices": [2]})[0] == 200
    url = f"/catalog/frameset/thumb?project={quote(str(workbench.project))}&name=colours&w=32"

    def colour(query=""):
        body = get_bytes(workbench.base, url + query)[0]
        return Image.open(io.BytesIO(body)).convert("RGB").getpixel((16, 16))

    # v2 is the blue frame alone: shown without a version; v1 begins with red.
    assert colour()[2] > 200 and colour("&version=2")[2] > 200
    assert colour("&version=1")[0] > 200
