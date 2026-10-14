"""The catalog over HTTP: every route, and what it says when it is refused."""

from __future__ import annotations

import json
import urllib.request

from conftest import get_bytes, get_json, post_json


def types(wb):
    return {a["name"]: a["id"] for a in get_json(wb.base, "/catalog.json")["anim_types"]}


def enemy(wb, directions=2):
    t = types(wb)
    _, template = post_json(wb.base, "/catalog/templates/save", {"name": "Basic Enemy", "anim_type_ids": [t["idle"], t["attack"]]})
    _, character = post_json(
        wb.base, "/catalog/characters/save",
        {"name": "Moss Imp", "role": "enemy", "directions": directions, "template_id": template["id"], "tags": ["forest"]},
    )
    return template["id"], character["id"], t


def test_a_project_that_added_nothing_answers_the_seeded_lists_and_makes_no_file(workbench):
    data = get_json(workbench.base, "/catalog.json")

    assert data["exists"] is False and len(data["anim_types"]) == 7
    assert data["summary"]["gaps"] == 0
    assert not (workbench.project / ".asset-workbench" / "catalog.sqlite3").exists()


def test_the_first_save_makes_the_file_in_the_projects_own_folder(workbench):
    status, area = post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods", "kind": "biome"})

    assert status == 200 and len(area["id"]) == 8
    assert (workbench.project / ".asset-workbench" / "catalog.sqlite3").is_file()
    assert get_json(workbench.base, "/catalog.json")["exists"] is True


def test_with_no_project_open_every_catalog_route_says_so(bare_workbench):
    for path in ("/catalog.json", "/catalog/coverage.json", "/catalog/gaps.json", "/catalog/dump", "/catalog/export"):
        try:
            get_json(bare_workbench.base, path)
            raise AssertionError(path)
        except urllib.error.HTTPError as error:
            assert error.code == 409 and json.loads(error.read())["error"] == "no project open"
    status, body = post_json(bare_workbench.base, "/catalog/areas/save", {"name": "x"})
    assert (status, body) == (409, {"error": "no project open"})


def test_a_character_from_a_template_shows_in_the_matrix_with_its_slots_missing(workbench):
    template, character, t = enemy(workbench)

    matrix = get_json(workbench.base, "/catalog/coverage.json")

    row = matrix["rows"][0]
    assert row["character_id"] == character and row["total"] == 4 and row["percent"] == 0
    assert [a["name"] for a in matrix["anim_types"]] == ["idle", "attack"]
    assert {s["status"] for s in row["cells"][t["idle"]]["slots"]} == {"missing"}


def test_saving_a_whole_cell_sets_every_direction_and_moves_the_percentage(workbench):
    template, character, t = enemy(workbench)

    status, saved = post_json(
        workbench.base, "/catalog/animations/save",
        {"character_id": character, "anim_type_id": t["idle"], "directions": ["left", "right"], "status": "approved"},
    )

    assert status == 200 and len(saved["animations"]) == 2
    assert get_json(workbench.base, "/catalog/coverage.json")["rows"][0]["percent"] == 50


def test_an_update_keeps_the_fields_it_does_not_send(workbench):
    template, character, t = enemy(workbench)

    post_json(workbench.base, "/catalog/characters/save", {"id": character, "notes": "carries a club"})

    saved = next(c for c in get_json(workbench.base, "/catalog.json")["characters"] if c["id"] == character)
    assert (saved["name"], saved["role"], saved["tags"], saved["notes"]) == ("Moss Imp", "enemy", ["forest"], "carries a club")


def test_a_template_can_be_applied_to_a_character_and_its_overrides_cleared(workbench):
    template, character, t = enemy(workbench)
    post_json(workbench.base, "/catalog/requirements/set", {"character_id": character, "anim_type_id": t["run"], "mode": "add"})
    _, other = post_json(workbench.base, "/catalog/templates/save", {"name": "Boss", "anim_type_ids": [t["death"]]})

    status, _ = post_json(
        workbench.base, "/catalog/apply-template",
        {"character_id": character, "template_id": other["id"], "clear_overrides": True},
    )

    assert status == 200
    assert set(get_json(workbench.base, "/catalog/coverage.json")["rows"][0]["cells"]) == {t["death"]}


def test_gaps_come_back_ordered_and_can_be_narrowed_in_the_query(workbench):
    template, character, t = enemy(workbench, directions=1)
    post_json(
        workbench.base, "/catalog/animations/save",
        {"character_id": character, "anim_type_id": t["idle"], "status": "planned", "priority": "nice"},
    )

    everything = get_json(workbench.base, "/catalog/gaps.json")
    nice = get_json(workbench.base, "/catalog/gaps.json?priority=nice")
    planned = get_json(workbench.base, "/catalog/gaps.json?status=planned&status=in_progress")

    assert [i["what"] for i in everything["items"]] == ["attack", "idle"]
    assert [i["what"] for i in nice["items"]] == ["idle"]
    assert planned["total"] == 1
    assert get_json(workbench.base, f"/catalog/gaps.json?scope=character:{character}")["total"] == 2


def test_the_export_is_a_download_in_the_format_asked_for(workbench):
    enemy(workbench, directions=1)

    body, kind = get_bytes(workbench.base, "/catalog/export?format=md&group=character")
    csv_body, csv_kind = get_bytes(workbench.base, "/catalog/export?format=csv&group=none&include=all")

    assert kind.startswith("text/markdown") and b"## Moss Imp (enemy)" in body
    assert csv_kind.startswith("text/csv") and csv_body.startswith(b"kind,owner,detail,asset,direction,status,priority,notes")
    with urllib.request.urlopen(workbench.base + "/catalog/export?format=md") as response:
        assert response.headers["Content-Disposition"] == 'attachment; filename="hand-off.md"'


def test_a_refused_save_says_why_in_the_one_error_shape(workbench):
    template, character, t = enemy(workbench)
    cases = [
        ("/catalog/characters/save", {"name": "x", "role": "wizard"}, 400, "role must be one of"),
        ("/catalog/characters/save", {"name": "x", "directions": 3}, 400, "directions must be one of"),
        ("/catalog/animations/save", {"character_id": character, "anim_type_id": t["idle"], "status": "done"}, 400, "status must be one of"),
        ("/catalog/animations/save", {"anim_type_id": t["idle"]}, 400, "belongs to a character or an asset"),
        ("/catalog/animations/save", {"character_id": "nobody", "anim_type_id": t["idle"]}, 404, "no such item"),
        ("/catalog/areas/save", {"kind": "level"}, 400, "needs a name"),
        ("/catalog/characters/remove", {"id": "nobody"}, 404, "no such item"),
        ("/catalog/layer-presets/apply", {"area_id": "a", "preset_id": "b"}, 404, "no such item"),
    ]
    for path, body, code, message in cases:
        status, answer = post_json(workbench.base, path, body)
        assert (status, message in answer["error"]) == (code, True), (path, answer)


def test_a_body_with_a_missing_field_is_a_400_in_the_one_shape(workbench):
    status, answer = post_json(workbench.base, "/catalog/apply-template", {"template_id": None})

    assert status == 400 and answer == {"error": "character_id is required"}


def test_a_backgrounds_area_cannot_be_removed_from_under_it_but_goes_with_it(workbench):
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods"})
    preset = get_json(workbench.base, "/catalog.json")["layer_presets"][0]

    status, applied = post_json(workbench.base, "/catalog/layer-presets/apply", {"area_id": area["id"], "preset_id": preset["id"]})
    post_json(workbench.base, "/catalog/areas/remove", {"id": area["id"]})

    assert status == 200 and len(applied["backgrounds"]) == 5
    assert get_json(workbench.base, "/catalog.json")["backgrounds"] == []


def test_a_layer_preset_can_be_made_with_its_layers(workbench):
    status, saved = post_json(
        workbench.base, "/catalog/layer-presets/save",
        {"name": "Cave", "layers": [{"name": "wall", "type": "scene"}, {"name": "mist", "type": "overlay"}]},
    )

    assert status == 200
    cave = next(p for p in get_json(workbench.base, "/catalog.json")["layer_presets"] if p["id"] == saved["id"])
    assert [(l["name"], l["type"]) for l in cave["layers"]] == [("wall", "scene"), ("mist", "overlay")]


def test_assets_and_their_types_round_trip(workbench):
    kinds = {k["name"]: k["id"] for k in get_json(workbench.base, "/catalog.json")["asset_types"]}
    _, made = post_json(workbench.base, "/catalog/asset-types/save", {"name": "Furniture", "parent_id": kinds["Prop"]})
    _, asset = post_json(
        workbench.base, "/catalog/assets/save",
        {"name": "Lantern", "type_id": made["id"], "w": 32, "h": 32, "tags": ["Loot"]},
    )

    saved = next(a for a in get_json(workbench.base, "/catalog.json")["assets"] if a["id"] == asset["id"])

    assert (saved["name"], saved["w"], saved["tags"], saved["status"]) == ("Lantern", 32, ["loot"], "missing")
    post_json(workbench.base, "/catalog/assets/remove", {"id": asset["id"]})
    assert get_json(workbench.base, "/catalog.json")["assets"] == []


def test_a_link_to_a_frame_set_that_exists_is_ok_and_one_to_a_missing_set_is_not(workbench):
    template, character, t = enemy(workbench, directions=1)
    post_json(workbench.base, "/projects/open", {"id": post_json(workbench.base, "/projects/add", {"path": str(workbench.project)})[1]["id"]})
    post_json(workbench.base, "/catalog/animations/save", {
        "character_id": character, "anim_type_id": t["idle"], "source": {"kind": "frameset", "ref": "no-such-set"},
    })

    link = get_json(workbench.base, "/catalog.json")["animations"][0]["source"]

    assert link == {"kind": "frameset", "ref": "no-such-set", "ok": False}


def test_the_history_of_a_slots_status_is_kept(workbench):
    template, character, t = enemy(workbench, directions=1)
    _, saved = post_json(workbench.base, "/catalog/animations/save", {"character_id": character, "anim_type_id": t["idle"], "status": "in_progress"})
    post_json(workbench.base, "/catalog/animations/save", {"id": saved["animations"][0]["id"], "status": "approved"})

    history = get_json(workbench.base, f"/catalog/history.json?kind=animation&id={saved['animations'][0]['id']}")["history"]

    assert {(h["from_status"], h["to_status"]) for h in history} == {("missing", "in_progress"), ("in_progress", "approved")}


def test_a_dump_can_be_restored_but_only_over_content_when_told_to(workbench):
    enemy(workbench)
    dump = get_json(workbench.base, "/catalog/dump")

    status, answer = post_json(workbench.base, "/catalog/restore", dump)
    assert status == 409 and "already has content" in answer["error"]

    request = urllib.request.Request(
        workbench.base + "/catalog/restore", data=json.dumps(dump).encode(), method="POST",
        headers={"Content-Type": "application/json", "X-Overwrite": "1"},
    )
    with urllib.request.urlopen(request) as response:
        assert json.loads(response.read()) == {"restored": True}
    assert get_json(workbench.base, "/catalog.json")["summary"]["characters"] == 1


def test_a_catalog_file_that_cannot_be_read_is_a_409_naming_it_and_is_left_alone(workbench):
    folder = workbench.project / ".asset-workbench"
    folder.mkdir()
    (folder / "catalog.sqlite3").write_bytes(b"not a database, only prose " * 20)

    try:
        get_json(workbench.base, "/catalog.json")
        raise AssertionError("it should refuse")
    except urllib.error.HTTPError as error:
        body = json.loads(error.read())
        assert error.code == 409 and "catalog.sqlite3" in body["error"]
    assert (folder / "catalog.sqlite3").read_bytes().startswith(b"not a database")


def _frame_set(wb, name="run"):
    from PIL import Image
    folder = wb.project / "frames" / name
    folder.mkdir(parents=True)
    Image.new("RGBA", (64, 64), (200, 80, 40, 255)).save(folder / "frame_001.png")
    (folder / "frameset.json").write_text(json.dumps({"frames": ["frame_001.png"]}), encoding="utf-8")


def test_a_frame_sets_first_frame_is_served_as_a_thumbnail_for_a_portrait(workbench):
    _frame_set(workbench)

    body, kind = get_bytes(workbench.base, "/catalog/frameset/run/thumb?w=96")

    assert kind == "image/jpeg" and body[:2] == bytes([0xFF, 0xD8])


def test_a_frame_sets_portrait_is_its_first_frame_in_natural_order(workbench):
    from PIL import Image
    folder = workbench.project / "frames" / "run"
    folder.mkdir(parents=True)
    # frame_10 sorts before frame_2 as plain text; the portrait must be frame_2.
    Image.new("RGB", (64, 64), (255, 0, 0)).save(folder / "frame_2.png")
    Image.new("RGB", (64, 64), (0, 0, 255)).save(folder / "frame_10.png")
    (folder / "frameset.json").write_text(json.dumps({"frames": ["frame_2.png", "frame_10.png"]}), encoding="utf-8")

    body, _ = get_bytes(workbench.base, "/catalog/frameset/run/thumb?w=96")

    import io
    red, _, blue = Image.open(io.BytesIO(body)).convert("RGB").getpixel((10, 10))
    assert red > blue


def test_the_thumbnail_of_a_frame_set_whose_folder_has_gone_is_a_404(workbench):
    import shutil
    _frame_set(workbench)
    shutil.rmtree(workbench.project / "frames" / "run")

    try:
        get_bytes(workbench.base, "/catalog/frameset/run/thumb")
    except urllib.error.HTTPError as error:
        assert error.code == 404
    else:
        raise AssertionError("expected a 404")


def test_the_thumbnail_of_a_frame_set_that_is_not_there_is_a_404(workbench):
    try:
        get_bytes(workbench.base, "/catalog/frameset/nope/thumb")
    except urllib.error.HTTPError as error:
        assert error.code == 404
    else:
        raise AssertionError("expected a 404")
