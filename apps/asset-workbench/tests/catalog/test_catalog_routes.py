"""The catalog over HTTP: every route, and what it says when it is refused."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from types import SimpleNamespace

from conftest import (
    game_base,
    get_answer,
    get_bytes,
    get_json,
    post_json,
    raw_status,
    render,
    save_animation,
)

from asset_workbench.features.catalog import recipe_steps
from asset_workbench.services.catalog_database import FILENAME, GameDatabase, shared
from asset_workbench.services.gallery_service import GalleryService


def types(wb):
    return {a["name"]: a["id"] for a in get_json(wb.base, "/catalog.json")["anim_types"]}


def enemy(wb, directions=2):
    t = types(wb)
    _, template = post_json(
        wb.base,
        "/catalog/templates/save",
        {"name": "Basic Enemy", "anim_type_ids": [t["idle"], t["attack"]]},
    )
    _, character = post_json(
        wb.base,
        "/catalog/characters/save",
        {
            "name": "Moss Imp",
            "role": "enemy",
            "directions": directions,
            "template_id": template["id"],
            "tags": ["forest"],
        },
    )
    return template["id"], character["id"], t


def test_a_catalog_that_added_nothing_answers_the_seeded_lists_and_makes_no_file(workbench):
    data = get_json(workbench.base, "/catalog.json")

    assert data["exists"] is False and len(data["anim_types"]) == 7
    assert data["summary"]["gaps"] == 0
    assert not (workbench.project / ".asset-workbench" / "catalog.sqlite3").exists()


def test_the_first_save_makes_the_games_own_file_in_its_folder(workbench):
    status, area = post_json(
        workbench.base, "/catalog/areas/save", {"name": "Whispering Woods", "kind": "biome"}
    )

    assert status == 200 and len(area["id"]) == 8
    assert (workbench.project / ".asset-workbench" / "catalog.sqlite3").is_file()
    assert get_json(workbench.base, "/catalog.json")["exists"] is True


def test_without_a_game_in_the_address_the_catalog_is_refused(bare_workbench):
    # The catalog is a game's: asked for without its prefix, it is refused (ADR 0009). Its
    # frame sets of every game (/catalog/framesets.json) answer with none named.
    for path in (
        "/catalog.json",
        "/catalog/coverage.json",
        "/catalog/gaps.json",
        "/catalog/dump",
    ):
        status, refused = get_answer(bare_workbench.base, path)
        assert (status, refused.get("code")) == (409, "game.unnamed"), (path, refused)
    status, refused = post_json(
        bare_workbench.base, "/catalog/areas/save", {"name": "Whispering Woods"}
    )
    assert (status, refused["code"]) == (409, "game.unnamed")


def test_each_game_keeps_its_own_catalog(bare_workbench, tmp_path):
    ids = []
    for name in ("forest", "meadow"):
        (tmp_path / name).mkdir()
        ids.append(
            post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / name)})[1]["id"]
        )
    forest, meadow = (game_base(bare_workbench, game) for game in ids)
    post_json(forest, "/catalog/areas/save", {"name": "Whispering Woods"})

    assert get_json(meadow, "/catalog.json")["areas"] == []

    assert [a["name"] for a in get_json(forest, "/catalog.json")["areas"]] == ["Whispering Woods"]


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
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "directions": ["left", "right"],
            "status": "approved",
        },
    )

    assert status == 200 and len(saved["animations"]) == 2
    assert get_json(workbench.base, "/catalog/coverage.json")["rows"][0]["percent"] == 50


def test_an_update_keeps_the_fields_it_does_not_send(workbench):
    template, character, t = enemy(workbench)

    post_json(
        workbench.base, "/catalog/characters/save", {"id": character, "notes": "carries a club"}
    )

    saved = next(
        c for c in get_json(workbench.base, "/catalog.json")["characters"] if c["id"] == character
    )
    assert (saved["name"], saved["role"], saved["tags"], saved["notes"]) == (
        "Moss Imp",
        "enemy",
        ["forest"],
        "carries a club",
    )


def test_a_template_can_be_applied_to_a_character_and_its_overrides_cleared(workbench):
    template, character, t = enemy(workbench)
    post_json(
        workbench.base,
        "/catalog/requirements/set",
        {"character_id": character, "anim_type_id": t["run"], "mode": "add"},
    )
    _, other = post_json(
        workbench.base, "/catalog/templates/save", {"name": "Boss", "anim_type_ids": [t["death"]]}
    )

    status, _ = post_json(
        workbench.base,
        "/catalog/apply-template",
        {"character_id": character, "template_id": other["id"], "clear_overrides": True},
    )

    assert status == 200
    assert set(get_json(workbench.base, "/catalog/coverage.json")["rows"][0]["cells"]) == {
        t["death"]
    }


def test_gaps_come_back_ordered_and_can_be_narrowed_in_the_query(workbench):
    template, character, t = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "status": "planned",
            "priority": "nice",
        },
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
    csv_body, csv_kind = get_bytes(
        workbench.base, "/catalog/export?format=csv&group=none&include=all"
    )

    assert kind.startswith("text/markdown") and b"## Moss Imp (enemy)" in body
    assert csv_kind.startswith("text/csv") and csv_body.startswith(
        b"kind,owner,detail,asset,direction,status,priority,notes"
    )
    with urllib.request.urlopen(workbench.base + "/catalog/export?format=md") as response:
        assert response.headers["Content-Disposition"] == 'attachment; filename="hand-off.md"'


def test_the_game_says_how_it_is_seen_and_keeps_it_across_the_catalog(workbench):
    assert get_json(workbench.base, "/catalog.json")["game"] == {"view": None}
    status, saved = post_json(workbench.base, "/catalog/game", {"view": "isometric"})
    assert (status, saved) == (200, {"view": "isometric"})
    enemy(workbench)  # another write leaves it as it is
    assert get_json(workbench.base, "/catalog.json")["game"] == {"view": "isometric"}
    assert post_json(workbench.base, "/catalog/game", {})[1] == {"view": "isometric"}
    status, refused = post_json(workbench.base, "/catalog/game", {"view": "sideways"})
    assert (status, refused["code"]) == (400, "catalog.view_unknown")
    assert post_json(workbench.base, "/catalog/game", {"view": None})[1] == {"view": None}


def test_a_refused_save_says_why_in_the_one_error_shape(workbench):
    template, character, t = enemy(workbench)
    cases = [
        ("/catalog/characters/save", {"name": "x", "role": "wizard"}, 400, "role must be one of"),
        (
            "/catalog/characters/save",
            {"name": "x", "directions": 3},
            400,
            "directions must be one of",
        ),
        (
            "/catalog/animations/save",
            {"character_id": character, "anim_type_id": t["idle"], "status": "done"},
            400,
            "status must be one of",
        ),
        (
            "/catalog/animations/save",
            {"anim_type_id": t["idle"]},
            400,
            "belongs to a character or an asset",
        ),
        (
            "/catalog/animations/save",
            {"character_id": "nobody", "anim_type_id": t["idle"]},
            404,
            "no such character",
        ),
        ("/catalog/areas/save", {"kind": "level"}, 400, "needs a name"),
        ("/catalog/characters/remove", {"id": "nobody"}, 404, "no such character"),
        ("/catalog/layer-presets/apply", {"area_id": "a", "preset_id": "b"}, 404, "no such area"),
    ]
    for path, body, code, message in cases:
        status, answer = post_json(workbench.base, path, body)
        assert (status, message in answer["message"]) == (code, True), (path, answer)


def test_a_body_with_a_missing_field_is_a_400_in_the_one_shape(workbench):
    status, answer = post_json(workbench.base, "/catalog/apply-template", {"template_id": None})

    missing = {
        "code": "validation.missing",
        "message": "character_id is required",
        "field": "character_id",
        "params": {"field": "character_id"},
    }
    assert status == 400 and answer == {
        "code": "validation.missing",
        "message": "character_id is required",
        "params": {"field": "character_id"},
        "errors": [missing],
    }


def test_a_backgrounds_area_cannot_be_removed_from_under_it_but_goes_with_it(workbench):
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods"})
    preset = get_json(workbench.base, "/catalog.json")["layer_presets"][0]

    status, applied = post_json(
        workbench.base,
        "/catalog/layer-presets/apply",
        {"area_id": area["id"], "preset_id": preset["id"]},
    )
    post_json(workbench.base, "/catalog/areas/remove", {"id": area["id"]})

    assert status == 200 and len(applied["backgrounds"]) == 5
    assert get_json(workbench.base, "/catalog.json")["backgrounds"] == []


def test_a_layer_preset_can_be_made_with_its_layers(workbench):
    status, saved = post_json(
        workbench.base,
        "/catalog/layer-presets/save",
        {
            "name": "Cave",
            "layers": [{"name": "wall", "type": "scene"}, {"name": "mist", "type": "overlay"}],
        },
    )

    assert status == 200
    cave = next(
        p
        for p in get_json(workbench.base, "/catalog.json")["layer_presets"]
        if p["id"] == saved["id"]
    )
    assert [(l["name"], l["type"]) for l in cave["layers"]] == [
        ("wall", "scene"),
        ("mist", "overlay"),
    ]


def test_assets_and_their_types_round_trip(workbench):
    kinds = {k["name"]: k["id"] for k in get_json(workbench.base, "/catalog.json")["asset_types"]}
    _, made = post_json(
        workbench.base,
        "/catalog/asset-types/save",
        {"name": "Furniture", "parent_id": kinds["Prop"]},
    )
    _, asset = post_json(
        workbench.base,
        "/catalog/assets/save",
        {"name": "Lantern", "type_id": made["id"], "w": 32, "h": 32, "tags": ["Loot"]},
    )

    saved = next(
        a for a in get_json(workbench.base, "/catalog.json")["assets"] if a["id"] == asset["id"]
    )

    assert (saved["name"], saved["w"], saved["tags"], saved["status"]) == (
        "Lantern",
        32,
        ["loot"],
        "missing",
    )
    post_json(workbench.base, "/catalog/assets/remove", {"id": asset["id"]})
    assert get_json(workbench.base, "/catalog.json")["assets"] == []


def test_a_link_to_a_frame_set_in_its_project_is_ok_and_one_to_a_missing_set_is_not(workbench):
    _frame_set(workbench)
    template, character, t = enemy(workbench, directions=2)
    project = str(workbench.project)
    for direction, ref in (("left", "run"), ("right", "no-such-set")):
        post_json(
            workbench.base,
            "/catalog/animations/save",
            {
                "character_id": character,
                "anim_type_id": t["idle"],
                "directions": [direction],
                "source": {"kind": "frameset", "ref": ref, "project": project},
            },
        )

    links = {
        a["direction"]: a["source"] for a in get_json(workbench.base, "/catalog.json")["animations"]
    }

    assert links["left"] == {
        "kind": "frameset",
        "ref": "run",
        "project": project,
        "ok": True,
        "stages": {
            "frames": True,
            "picked": False,
            "cutout": False,
            "sheet": False,
            "animation": False,
        },
    }
    assert links["right"]["ok"] is False and "stages" not in links["right"]


def test_a_linked_frame_set_reports_the_stages_it_has_been_through(workbench):
    _frame_set(workbench)
    out = workbench.project / "out"
    (out / "picked" / "run").mkdir(parents=True)
    (out / "picked" / "run" / "frame_001.png").write_bytes(b"x")
    (out / "cutouts" / "run").mkdir(parents=True)  # an empty folder is not a stage reached
    template, character, t = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "source": {"kind": "frameset", "ref": "run", "project": str(workbench.project)},
        },
    )

    stages = get_json(workbench.base, "/catalog.json")["animations"][0]["source"]["stages"]

    assert stages == {
        "frames": True,
        "picked": True,
        "cutout": False,
        "sheet": False,
        "animation": False,
    }


def test_a_set_cut_out_from_a_linked_set_is_its_cutout_and_the_sets_are_listed_once(
    workbench, monkeypatch
):
    from asset_workbench.features.catalog import catalog_links

    _frame_set(workbench)
    _frame_set(workbench, "walk")
    cut = workbench.project / "frames" / "run-cut"
    cut.mkdir()
    manifest = {"frames": [], "source": {"kind": "remove-background", "set": "run"}}
    (cut / "frameset.json").write_text(json.dumps(manifest), encoding="utf-8")
    template, character, t = enemy(workbench, directions=2)
    for direction, ref in (("left", "run"), ("right", "walk")):
        post_json(
            workbench.base,
            "/catalog/animations/save",
            {
                "character_id": character,
                "anim_type_id": t["idle"],
                "directions": [direction],
                "source": {"kind": "frameset", "ref": ref, "project": str(workbench.project)},
            },
        )
    listed = []
    real = catalog_links.project_sets_of
    monkeypatch.setattr(
        catalog_links, "project_sets_of", lambda p: listed.append(p["path"]) or real(p)
    )

    animations = get_json(workbench.base, "/catalog.json")["animations"]

    stages = {a["direction"]: a["source"]["stages"] for a in animations}
    assert stages["left"]["cutout"] is True and stages["right"]["cutout"] is False
    # Two links into one project, and the check, the stages and the cut-out read one listing.
    assert len(listed) == 1


def test_a_frame_set_link_in_a_folder_that_is_not_a_project_does_not_resolve(workbench, tmp_path):
    template, character, t = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "source": {"kind": "frameset", "ref": "run", "project": str(tmp_path / "elsewhere")},
        },
    )

    assert get_json(workbench.base, "/catalog.json")["animations"][0]["source"]["ok"] is False


def test_the_frame_sets_of_every_known_project_are_listed_for_the_picker(workbench):
    _frame_set(workbench)

    projects = get_json(workbench.base, "/catalog/framesets.json")["projects"]

    held = next(p for p in projects if p["path"] == str(workbench.project))
    assert [s["name"] for s in held["sets"]] == ["run"]


def test_the_history_of_a_slots_status_is_kept(workbench):
    template, character, t = enemy(workbench, directions=1)
    _, saved = post_json(
        workbench.base,
        "/catalog/animations/save",
        {"character_id": character, "anim_type_id": t["idle"], "status": "in_progress"},
    )
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {"id": saved["animations"][0]["id"], "status": "approved"},
    )

    history = get_json(
        workbench.base, f"/catalog/history.json?kind=animation&id={saved['animations'][0]['id']}"
    )["history"]

    assert {(h["from_status"], h["to_status"]) for h in history} == {
        ("missing", "in_progress"),
        ("in_progress", "approved"),
    }


def test_a_dump_can_be_restored_but_only_over_content_when_told_to(workbench):
    enemy(workbench)
    dump = get_json(workbench.base, "/catalog/dump")

    status, answer = post_json(workbench.base, "/catalog/restore", dump)
    assert (status, answer["code"]) == (409, "catalog.has_content")

    request = urllib.request.Request(
        workbench.base + "/catalog/restore",
        data=json.dumps(dump).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "X-Overwrite": "1"},
    )
    with urllib.request.urlopen(request) as response:
        assert json.loads(response.read()) == {"restored": True}
    assert get_json(workbench.base, "/catalog.json")["summary"]["characters"] == 1


def test_a_catalog_file_that_cannot_be_read_is_a_409_naming_it_and_is_left_alone(workbench):
    folder = workbench.project / ".asset-workbench"
    folder.mkdir(exist_ok=True)
    (folder / "catalog.sqlite3").write_bytes(b"not a database, only prose " * 20)

    try:
        get_json(workbench.base, "/catalog.json")
        raise AssertionError("it should refuse")
    except urllib.error.HTTPError as error:
        body = json.loads(error.read())
        assert error.code == 409 and "catalog.sqlite3" in body["message"]
    assert (folder / "catalog.sqlite3").read_bytes().startswith(b"not a database")


def thumb(wb, name, project=None):
    query = urllib.parse.urlencode({"project": str(project or wb.project), "name": name})
    return f"/catalog/frameset/thumb?{query}"


def _frame_set(wb, name="run"):
    from PIL import Image

    folder = wb.project / "frames" / name
    folder.mkdir(parents=True)
    Image.new("RGBA", (64, 64), (200, 80, 40, 255)).save(folder / "frame_001.png")
    (folder / "frameset.json").write_text(
        json.dumps({"frames": ["frame_001.png"]}), encoding="utf-8"
    )


def test_a_frame_sets_first_frame_is_served_as_a_thumbnail_for_a_portrait(workbench):
    _frame_set(workbench)

    body, kind = get_bytes(workbench.base, thumb(workbench, "run") + "&w=96")

    assert kind == "image/jpeg" and body[:2] == bytes([0xFF, 0xD8])


def test_a_frame_sets_portrait_is_its_first_frame_in_natural_order(workbench):
    from PIL import Image

    folder = workbench.project / "frames" / "run"
    folder.mkdir(parents=True)
    # frame_10 sorts before frame_2 as plain text; the portrait must be frame_2.
    Image.new("RGB", (64, 64), (255, 0, 0)).save(folder / "frame_2.png")
    Image.new("RGB", (64, 64), (0, 0, 255)).save(folder / "frame_10.png")
    (folder / "frameset.json").write_text(
        json.dumps({"frames": ["frame_2.png", "frame_10.png"]}), encoding="utf-8"
    )

    body, _ = get_bytes(workbench.base, thumb(workbench, "run") + "&w=96")

    import io

    red, _, blue = Image.open(io.BytesIO(body)).convert("RGB").getpixel((10, 10))
    assert red > blue


def test_the_thumbnail_of_a_frame_set_whose_folder_has_gone_is_a_404(workbench):
    import shutil

    _frame_set(workbench)
    shutil.rmtree(workbench.project / "frames" / "run")

    try:
        get_bytes(workbench.base, thumb(workbench, "run"))
    except urllib.error.HTTPError as error:
        assert error.code == 404
    else:
        raise AssertionError("expected a 404")


def test_the_thumbnail_of_a_frame_set_that_is_not_there_is_a_404(workbench):
    try:
        get_bytes(workbench.base, thumb(workbench, "nope"))
    except urllib.error.HTTPError as error:
        assert error.code == 404
    else:
        raise AssertionError("expected a 404")


def test_the_thumbnail_route_reads_no_folder_that_is_not_a_known_project(workbench, tmp_path):
    from PIL import Image

    folder = tmp_path / "elsewhere" / "frames" / "run"
    folder.mkdir(parents=True)
    Image.new("RGB", (64, 64)).save(folder / "frame_1.png")
    (folder / "frameset.json").write_text(json.dumps({"frames": ["frame_1.png"]}), encoding="utf-8")

    try:
        get_bytes(workbench.base, thumb(workbench, "run", tmp_path / "elsewhere"))
    except urllib.error.HTTPError as error:
        assert error.code == 404
    else:
        raise AssertionError("expected a 404")


def made_from(wb, count=3, **body):
    images = render(wb, save=False)[:count]
    ids = [image["id"] for image in images]
    status, answer = post_json(
        wb.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids, **body}
    )
    return ids, status, answer


def test_a_character_made_from_renders_keeps_them_in_the_library_and_links_them_in_order(workbench):
    ids, status, answer = made_from(workbench, portrait=1, role="npc", description="a red fox girl")

    assert status == 200, answer
    saved = next(
        c
        for c in get_json(workbench.base, "/catalog.json")["characters"]
        if c["id"] == answer["id"]
    )
    library = [entry["id"] for entry in get_json(workbench.base, "/library.json")["entries"]]
    refs = [link["ref"] for link in saved["references"]]
    assert (saved["name"], saved["role"], saved["description"]) == ("Mira", "npc", "a red fox girl")
    assert refs == [
        e["id"]
        for e in sorted(
            get_json(workbench.base, "/library.json")["entries"],
            key=lambda e: ids.index(e["render_id"]),
        )
    ]
    assert all(link["kind"] == "library" and link["ok"] for link in saved["references"])
    assert saved["portrait"]["ref"] == refs[1] and set(refs) <= set(library)


def test_making_two_characters_from_the_same_render_does_not_save_it_twice(workbench):
    images = render(workbench, save=False)[:2]
    ids = [image["id"] for image in images]

    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids}
    )
    post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Mira II", "render_ids": ids[:1]},
    )

    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2


def test_a_character_links_the_kept_rows_when_the_assets_mirror_the_renders_meanwhile(
    workbench, monkeypatch
):
    """The page reads the assets while a character is made; that read writes each render's row
    to review, and keeping the render becomes that row. The character links the rows kept."""
    from asset_workbench.services.saves import SaveFlow

    copy_in = SaveFlow._copy_in

    def mirrored_meanwhile(self, studio, images, *args, **kwargs):
        answer = copy_in(self, studio, images, *args, **kwargs)
        get_json(workbench.base, "/tags.json")  # a read that mirrors the renders first
        return answer

    monkeypatch.setattr(SaveFlow, "_copy_in", mirrored_meanwhile)
    ids = [image["id"] for image in render(workbench, save=False)[:2]]

    status, answer = post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids}
    )

    assert status == 200, answer
    library = {e["id"] for e in get_json(workbench.base, "/library.json")["entries"]}
    saved = next(c for c in get_json(workbench.base, "/catalog.json")["characters"])
    refs = [link["ref"] for link in saved["references"]]
    assert len(refs) == 2 and set(refs) <= library, (refs, library)
    assert all(link["ok"] for link in saved["references"])


def test_removing_a_character_removes_its_references_but_not_the_library_entries(workbench):
    _, _, answer = made_from(workbench, count=2)

    post_json(workbench.base, "/catalog/characters/remove", {"id": answer["id"]})

    assert get_json(workbench.base, "/catalog.json")["characters"] == []
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2


def test_references_sent_with_a_save_replace_the_old_ones_and_none_leaves_them(workbench):
    _, _, answer = made_from(workbench, count=2)
    character = next(
        c
        for c in get_json(workbench.base, "/catalog.json")["characters"]
        if c["id"] == answer["id"]
    )
    first, second = (link["ref"] for link in character["references"])

    post_json(workbench.base, "/catalog/characters/save", {"id": answer["id"], "notes": "x"})
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": answer["id"], "references": [{"kind": "library", "ref": second}]},
    )

    saved = next(
        c
        for c in get_json(workbench.base, "/catalog.json")["characters"]
        if c["id"] == answer["id"]
    )
    assert [link["ref"] for link in saved["references"]] == [second] and first != second


def test_renders_added_to_references_go_after_them_and_one_it_has_stays_where_it_is(workbench):
    images = render(workbench, save=False)[:3]
    ids = [image["id"] for image in images]
    _, made = post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )

    status, answer = post_json(
        workbench.base,
        "/catalog/characters/add-references",
        {"id": made["id"], "render_ids": [ids[2], ids[0], ids[1]]},
    )

    assert status == 200 and answer == {"id": made["id"], "added": 2}
    by_render = {
        e["id"]: e["render_id"] for e in get_json(workbench.base, "/library.json")["entries"]
    }
    (saved,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [by_render[link["ref"]] for link in saved["references"]] == [ids[0], ids[2], ids[1]]
    assert saved["portrait"]["ref"] == saved["references"][0]["ref"]


def test_pictures_of_every_kind_are_added_in_the_order_picked_and_one_made_the_portrait(workbench):
    images = render(workbench, save=False)[:3]
    ids = [image["id"] for image in images]
    _, made = post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )
    post_json(workbench.base, "/assets/state", {"ids": [ids[1]], "state": "kept"})
    entry = next(
        e for e in get_json(workbench.base, "/library.json")["entries"] if e["render_id"] == ids[1]
    )

    status, answer = post_json(
        workbench.base,
        "/catalog/characters/add-references",
        {
            "id": made["id"],
            "pictures": [
                {"kind": "render", "ref": ids[2]},
                {"kind": "library", "ref": entry["id"]},
            ],
            "portrait": 1,
        },
    )

    assert status == 200 and answer["added"] == 2, answer
    by_render = {
        e["id"]: e["render_id"] for e in get_json(workbench.base, "/library.json")["entries"]
    }
    (saved,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [by_render[link["ref"]] for link in saved["references"]] == [ids[0], ids[2], ids[1]]
    assert saved["portrait"]["ref"] == entry["id"] and saved["name"] == "Mira"


def test_adding_pictures_refuses_an_unknown_kind_a_portrait_outside_and_nothing(workbench):
    images = render(workbench, save=False)[:1]
    _, made = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Mira", "render_ids": [images[0]["id"]]},
    )
    cases = [
        ({"id": made["id"]}, "catalog.no_images"),
        ({"id": made["id"], "pictures": [{"kind": "clip", "ref": "x"}]}, "catalog.link_malformed"),
        (
            {
                "id": made["id"],
                "pictures": [{"kind": "render", "ref": images[0]["id"]}],
                "portrait": 2,
            },
            "catalog.portrait_not_chosen",
        ),
    ]
    for body, code in cases:
        status, answer = post_json(workbench.base, "/catalog/characters/add-references", body)
        assert (status, answer["code"]) == (400, code), (body, answer)


def test_adding_references_refuses_an_unknown_character_before_keeping_anything(workbench):
    images = render(workbench, save=False)[:1]

    status, answer = post_json(
        workbench.base,
        "/catalog/characters/add-references",
        {"id": "nobody", "render_ids": [images[0]["id"]]},
    )

    assert (status, answer["code"]) == (404, "catalog.missing")
    assert get_json(workbench.base, "/library.json")["entries"] == []


def test_a_character_from_images_refuses_nothing_chosen_and_a_portrait_outside_the_choice(
    workbench,
):
    images = render(workbench, save=False)[:1]
    cases = [
        ({"name": "Mira"}, 400, "pick at least one image"),
        (
            {"name": "Mira", "render_ids": [images[0]["id"]], "portrait": 3},
            400,
            "portrait is one of",
        ),
        ({"name": "Mira", "render_ids": ["nope"]}, 404, "no render nope in this project"),
        ({"name": "Mira", "library_ids": ["nope"]}, 404, "no library entry nope"),
        ({"name": " ", "render_ids": [images[0]["id"]]}, 400, "needs a name"),
    ]
    for body, code, message in cases:
        status, answer = post_json(workbench.base, "/catalog/characters/from-images", body)
        assert (status, message in answer["message"]) == (code, True), (body, answer)


def test_an_asset_from_renders_keeps_only_the_chosen_one_as_its_source(workbench):
    images = render(workbench, save=False)[:3]
    ids = [image["id"] for image in images]
    (kind,) = [
        t
        for t in get_json(workbench.base, "/catalog.json")["asset_types"]
        if t["name"] == "Destructible"
    ]

    status, answer = post_json(
        workbench.base,
        "/catalog/assets/from-images",
        {
            "name": "Cracked block",
            "render_ids": ids,
            "portrait": 2,
            "type_id": kind["id"],
            "w": 32,
            "h": 32,
            "priority": "nice",
            "notes": "breaks in two hits",
        },
    )

    assert status == 200, answer
    (entry,) = get_json(workbench.base, "/library.json")["entries"]
    (asset,) = get_json(workbench.base, "/catalog.json")["assets"]
    assert entry["render_id"] == ids[2]
    assert (
        asset["name"],
        asset["type_id"],
        asset["w"],
        asset["h"],
        asset["priority"],
        asset["notes"],
    ) == ("Cracked block", kind["id"], 32, 32, "nice", "breaks in two hits")
    assert (asset["source"]["kind"], asset["source"]["ref"]) == ("library", entry["id"])


def test_a_background_from_a_render_goes_in_a_new_area_named_for_it(workbench):
    images = render(workbench, save=False)[:1]

    status, answer = post_json(
        workbench.base,
        "/catalog/backgrounds/from-images",
        {
            "name": "Wall",
            "render_ids": [images[0]["id"]],
            "area_name": "Castle",
            "type": "tileset",
            "tileable": True,
        },
    )

    assert status == 200, answer
    data = get_json(workbench.base, "/catalog.json")
    (area,) = [a for a in data["areas"] if a["name"] == "Castle"]
    (background,) = data["backgrounds"]
    assert answer["area_id"] == area["id"] == background["area_id"]
    assert (background["name"], background["type"], background["tileable"]) == (
        "Wall",
        "tileset",
        True,
    )


def test_an_asset_or_a_background_from_images_refuses_before_keeping_anything(workbench):
    images = render(workbench, save=False)[:1]
    one = [images[0]["id"]]
    cases = [
        ("assets", {"name": "Block"}, 400, "catalog.no_images"),
        (
            "assets",
            {"name": "Block", "render_ids": one, "portrait": 1},
            400,
            "catalog.portrait_not_chosen",
        ),
        ("assets", {"name": "Block", "library_ids": ["nope"]}, 404, "library.missing"),
        ("backgrounds", {"name": "Wall", "render_ids": one}, 400, "catalog.background_owner"),
    ]
    for route, body, code, error in cases:
        status, answer = post_json(workbench.base, f"/catalog/{route}/from-images", body)
        assert (status, answer["code"]) == (code, error), (route, body, answer)
    assert get_json(workbench.base, "/library.json")["entries"] == []


def test_a_from_images_save_that_is_refused_keeps_no_picture(workbench):
    one = {"render_ids": [render(workbench, save=False)[0]["id"]]}
    assert post_json(workbench.base, "/catalog/characters/save", {"name": "Mira"})[0] == 200
    nowhere = {"name": "Wall", **one, "area_id": "nope"}
    # The area is made before the background is refused, and goes with it.
    bad_type = {"name": "Wall", **one, "area_name": "Cellar", "type": "nope"}
    cases = [
        ("characters", {"name": "mira", **one}, "catalog.name_taken"),
        ("characters", {"name": "Fox", **one, "tags": ["x" * 25]}, "tag.too_long"),
        ("assets", {"name": "Block", **one, "type_id": "nope"}, "catalog.missing"),
        ("backgrounds", nowhere, "catalog.missing"),
        ("backgrounds", bad_type, "catalog.not_one_of"),
    ]
    for route, body, code in cases:
        _, answer = post_json(workbench.base, f"/catalog/{route}/from-images", body)
        assert answer["code"] == code, (route, body, answer)
    assert get_json(workbench.base, "/library.json")["entries"] == []
    held = get_json(workbench.base, "/catalog.json")
    assert [row["name"] for row in held["characters"]] == ["Mira"]
    assert held["areas"] == held["assets"] == held["backgrounds"] == []


# ---- a character's standing height -------------------------------------------------------


def _walker_set(wb, tmp_path, heights, name="walk"):
    """Import a set of cutouts, each a figure `h` tall standing on row 60 of a transparent cell."""
    from PIL import Image

    folder = tmp_path / f"{name}-source"
    folder.mkdir()
    for n, h in enumerate(heights):
        image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        for y in range(60 - h, 60):
            for x in range(26, 38):
                image.putpixel((x, y), (200, 80, 40, 255))
        image.save(folder / f"f_{n}.png")
    status, made = post_json(
        wb.base, "/build/frames/import", {"source": "folder", "path": str(folder), "name": name}
    )
    assert status == 200, made


def test_a_character_keeps_a_standing_height_a_variant_inherits_it_and_blank_clears_it(workbench):
    _, knight = post_json(
        workbench.base, "/catalog/characters/save", {"name": "Knight", "standing_height": 64}
    )
    _, ember = post_json(
        workbench.base, "/catalog/characters/save", {"name": "Ember", "variant_of": knight["id"]}
    )

    characters = {c["name"]: c for c in get_json(workbench.base, "/catalog.json")["characters"]}
    assert (
        characters["Knight"]["standing_height"] == 64
        and characters["Knight"]["effective_height"] == 64
    )
    assert (
        characters["Ember"]["standing_height"] is None
        and characters["Ember"]["effective_height"] == 64
    )

    post_json(
        workbench.base, "/catalog/characters/save", {"id": ember["id"], "standing_height": "72"}
    )
    post_json(
        workbench.base, "/catalog/characters/save", {"id": knight["id"], "standing_height": None}
    )
    characters = {c["name"]: c for c in get_json(workbench.base, "/catalog.json")["characters"]}
    assert characters["Knight"]["effective_height"] is None
    assert characters["Ember"]["effective_height"] == 72

    for bad, why in ((0, "at least 1"), ("tall", "valid integer"), (5000, "at most 4096")):
        status, body = post_json(
            workbench.base, "/catalog/characters/save", {"id": knight["id"], "standing_height": bad}
        )
        assert status == 400 and why in body["message"]


def test_the_sizes_of_a_character_are_read_from_the_sets_its_animations_link_to(
    workbench, tmp_path
):
    _walker_set(workbench, tmp_path, [40, 42, 38], name="walk")
    _walker_set(workbench, tmp_path, [44, 44], name="run")
    template, character, t = enemy(workbench, directions=1)
    post_json(workbench.base, "/catalog/characters/save", {"id": character, "standing_height": 41})
    for anim, ref in (("idle", "walk"), ("attack", "run"), ("idle", "missing")):
        post_json(
            workbench.base,
            "/catalog/animations/save",
            {
                "character_id": character,
                "anim_type_id": t[anim],
                "directions": ["left"] if ref == "missing" else None,
                "source": {"kind": "frameset", "ref": ref, "project": str(workbench.project)},
            },
        )

    sizes = get_json(workbench.base, f"/catalog/characters/{character}/sizes.json")

    assert {s["name"]: (s["median"], s["min"], s["max"]) for s in sizes["sets"]} == {
        "walk": (40, 38, 42),
        "run": (44, 44, 44),
    }
    assert (sizes["min"], sizes["max"], sizes["standing"]) == (40, 44, 41)
    try:
        get_json(workbench.base, "/catalog/characters/nope/sizes.json")
    except urllib.error.HTTPError as refused:
        assert refused.code == 404
    else:
        raise AssertionError("a character that is not there has no sizes")


def test_the_sizes_of_a_character_are_of_the_version_each_link_means(workbench, tmp_path):
    _walker_set(workbench, tmp_path, [40, 20, 20], name="walk")
    _, character, t = enemy(workbench, directions=1)
    post_json(workbench.base, "/build/pick/save", {"indices": [0]})
    link = {"kind": "frameset", "ref": "walk", "project": str(workbench.project)}
    for kind, version in (("idle", None), ("walk", 2), ("run", 1), ("attack", 9)):
        slot = {"character_id": character, "anim_type_id": t[kind]}
        body = {**slot, "source": {**link, "version": version}}
        assert post_json(workbench.base, "/catalog/animations/save", body)[0] == 200

    sizes = get_json(workbench.base, f"/catalog/characters/{character}/sizes.json")

    # The current (2, also named as such: once), and the first; the one that is not there is left out.
    assert sorted((s["frames"], s["median"]) for s in sizes["sets"]) == [(1, 40), (3, 20)]


def test_the_open_set_belongs_to_the_character_whose_animation_links_it(workbench, tmp_path):
    _walker_set(workbench, tmp_path, [40, 40], name="walk")
    template, character, t = enemy(workbench, directions=1)
    assert get_json(workbench.base, "/catalog/standing.json") == {"character": None, "height": None}

    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "source": {"kind": "frameset", "ref": "walk", "project": str(workbench.project)},
        },
    )
    assert (
        get_json(workbench.base, "/catalog/standing.json")["character"] is None
    )  # linked, but no height yet

    post_json(workbench.base, "/catalog/characters/save", {"id": character, "standing_height": 48})
    assert get_json(workbench.base, "/catalog/standing.json") == {
        "character": {"id": character, "name": "Moss Imp"},
        "height": 48,
    }


# ---- a slot's files and scenes ---------------------------------------------------------


def test_a_slot_keeps_its_sheet_and_animation_and_a_blank_takes_them_away(workbench):
    _, character, t = enemy(workbench)
    _, saved = post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "direction": "left",
            "sheet_ref": "e1",
            "anim_ref": "e2",
        },
    )
    slot = saved["animations"][0]
    assert (slot["sheet_ref"], slot["anim_ref"]) == ("e1", "e2")

    post_json(workbench.base, "/catalog/animations/save", {"id": slot["id"], "status": "approved"})
    kept = get_json(workbench.base, "/catalog.json")["animations"][0]
    assert (kept["sheet_ref"], kept["anim_ref"], kept["status"]) == ("e1", "e2", "approved")

    post_json(workbench.base, "/catalog/animations/save", {"id": slot["id"], "sheet_ref": ""})
    assert get_json(workbench.base, "/catalog.json")["animations"][0]["sheet_ref"] is None


def _scene(wb):
    _, character, t = enemy(wb)
    _, saved = post_json(
        wb.base,
        "/catalog/animations/save",
        {"character_id": character, "anim_type_id": t["attack"], "direction": "right"},
    )
    slot = saved["animations"][0]["id"]
    status, scene = post_json(
        wb.base,
        "/catalog/scenes/save",
        {
            "character_id": character,
            "name": "sword swing",
            "status": "in_progress",
            "length_ms": 520,
            "source": {"kind": "library", "ref": "c1"},
            "layers": [{"animation_id": slot}, {"label": "sword"}],
            "cues": [
                {"track_ref": "t2", "at_ms": 195, "frame": 2},
                {"track_ref": "t1", "label": "grunt", "at_ms": 60, "gain_db": -3},
            ],
        },
    )
    assert status == 200, scene
    return character, slot, scene


def test_a_scene_keeps_its_layers_in_order_and_its_cues_by_time(workbench):
    _, slot, scene = _scene(workbench)

    assert [(l["animation_id"], l["label"]) for l in scene["layers"]] == [
        (slot, ""),
        (None, "sword"),
    ]
    assert [(c["at_ms"], c["track_ref"], c["gain_db"]) for c in scene["cues"]] == [
        (60, "t1", -3.0),
        (195, "t2", 0.0),
    ]
    listed = get_json(workbench.base, "/catalog.json")["scenes"]
    assert [s["name"] for s in listed] == ["sword swing"]
    assert listed[0]["source"]["kind"] == "library" and listed[0]["source"]["ok"] is False


def test_saving_a_scene_without_its_lists_keeps_them_and_sending_one_replaces_it(workbench):
    _, _, scene = _scene(workbench)

    _, kept = post_json(
        workbench.base, "/catalog/scenes/save", {"id": scene["id"], "status": "approved"}
    )
    assert len(kept["layers"]) == 2 and len(kept["cues"]) == 2 and kept["name"] == "sword swing"

    _, replaced = post_json(
        workbench.base,
        "/catalog/scenes/save",
        {"id": scene["id"], "cues": [{"label": "thud", "at_ms": 400}]},
    )
    assert [(c["label"], c["at_ms"]) for c in replaced["cues"]] == [("thud", 400)] and len(
        replaced["layers"]
    ) == 2

    history = get_json(workbench.base, f"/catalog/history.json?kind=scene&id={scene['id']}")[
        "history"
    ]
    assert {(h["from_status"], h["to_status"]) for h in history} == {
        ("missing", "in_progress"),
        ("in_progress", "approved"),
    }


def test_a_removed_slot_leaves_its_layer_and_a_removed_character_takes_its_scenes(workbench):
    character, slot, scene = _scene(workbench)

    post_json(workbench.base, "/catalog/animations/remove", {"id": slot})
    layers = get_json(workbench.base, "/catalog.json")["scenes"][0]["layers"]
    assert [l["animation_id"] for l in layers] == [None, None]

    post_json(workbench.base, "/catalog/characters/remove", {"id": character})
    assert get_json(workbench.base, "/catalog.json")["scenes"] == []


def test_a_scene_is_refused_in_words(workbench):
    character, _, scene = _scene(workbench)
    for body, code, why in (
        ({"name": "x"}, 400, "belongs to a character or an asset"),
        ({"character_id": character}, 400, "needs a name"),
        ({"character_id": character, "name": "sword swing"}, 400, "already a scene named"),
        ({"character_id": "nobody", "name": "x"}, 404, "no such"),
        ({"id": scene["id"], "status": "done"}, 400, "status must be one of"),
        ({"id": scene["id"], "layers": [{}]}, 400, "a slot or has a label"),
        ({"id": scene["id"], "layers": [{"animation_id": "nope"}]}, 404, "no such animation"),
        ({"id": scene["id"], "cues": [{"at_ms": 5}]}, 400, "names a track or has a label"),
        ({"id": scene["id"], "cues": [{"label": "x", "at_ms": -1}]}, 400, "0 ms or later"),
        ({"id": scene["id"], "cues": [{"label": "x", "gain_db": 40}]}, 400, "between -60 and 24"),
    ):
        status, answer = post_json(workbench.base, "/catalog/scenes/save", body)
        assert status == code and why in answer["message"], (body, answer)


def test_scenes_go_out_with_a_dump_and_come_back_with_a_restore(workbench):
    _, _, scene = _scene(workbench)
    dump = get_json(workbench.base, "/catalog/dump")
    assert {"scenes", "scene_layers", "scene_cues"} <= set(dump["tables"])

    post_json(workbench.base, "/catalog/scenes/remove", {"id": scene["id"]})
    request = urllib.request.Request(
        workbench.base + "/catalog/restore",
        data=json.dumps(dump).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "X-Overwrite": "1"},
    )
    urllib.request.urlopen(request).close()
    back = get_json(workbench.base, "/catalog.json")["scenes"]
    assert [(s["name"], len(s["layers"]), len(s["cues"])) for s in back] == [("sword swing", 2, 2)]


def _built_slot(wb, **slot):
    """Three renders built into the frame set deer-walk, and Moss Imp's idle linked to it."""
    ids = [image["id"] for image in render(wb)][:3]
    assert (
        post_json(wb.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})[0]
        == 200
    )
    _, character, t = enemy(wb, directions=1)
    _, saved = post_json(
        wb.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "status": "in_progress",
            "source": {"kind": "frameset", "ref": "deer-walk", "project": str(wb.project)},
            **slot,
        },
    )
    return saved["animations"][0]["id"]


def _slot(wb, slot_id):
    return next(a for a in get_json(wb.base, "/catalog.json")["animations"] if a["id"] == slot_id)


def test_a_pack_and_an_animate_save_point_the_slot_built_from_the_set_at_what_they_made(workbench):
    slot_id = _built_slot(workbench)

    _, saved = post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    save_animation(workbench.base)
    # The save says it filled the slot, and a second save of the same sheet fills none.
    again = {"mode": "grid", "columns": 3}
    _, resaved = post_json(workbench.base, "/build/pack/save", again, headers={"X-Overwrite": "1"})
    assert (saved["slots_filled"], resaved["slots_filled"]) == (1, 0)

    slot = _slot(workbench, slot_id)
    entries = {e["kind"]: e["id"] for e in get_json(workbench.base, "/library.json")["entries"]}
    assert slot["sheet_ref"] == entries["sheet"] and slot["anim_ref"] == entries["animation"]
    assert slot["sheet_ok"] and slot["anim_ok"] and slot["status"] == "in_progress"
    assert slot["source"]["stages"]["sheet"] and slot["source"]["stages"]["animation"]


def test_a_save_leaves_a_link_set_by_hand_and_a_link_to_a_lost_entry_is_not_done(workbench):
    slot_id = _built_slot(workbench, sheet_ref="by-hand")

    _, saved = post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    assert saved["slots_filled"] == 0

    slot = _slot(workbench, slot_id)
    # The library has the new sheet, and the provenance guess would call the stage done; the
    # slot's own link wins, and it points at nothing.
    assert slot["sheet_ref"] == "by-hand" and slot["sheet_ok"] is False
    assert slot["source"]["stages"]["sheet"] is False


def _built_files(wb):
    """deer-walk packed and animated; the library ids of its sheet and its animation."""
    ids = [image["id"] for image in render(wb)][:3]
    post_json(wb.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    post_json(wb.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    save_animation(wb.base)
    return {e["kind"]: e["id"] for e in get_json(wb.base, "/library.json")["entries"]}


def test_an_animation_file_becomes_a_scenes_file_new_or_already_there(workbench):
    # Layers no longer makes a composed file; a scene made before points at a library animation.
    ref = _built_files(workbench)["animation"]
    _, character, _ = enemy(workbench)
    source = {"kind": "library", "ref": ref}

    status, made = post_json(
        workbench.base,
        "/catalog/scenes/save",
        {"character_id": character, "name": "graze", "source": source, "length_ms": 375},
    )

    assert status == 200, made
    assert made["source"]["ref"] == ref and made["length_ms"] == 375
    _, other = post_json(
        workbench.base, "/catalog/scenes/save", {"character_id": character, "name": "rest"}
    )
    _, linked = post_json(
        workbench.base, "/catalog/scenes/save", {"id": other["id"], "source": source}
    )
    assert linked["source"]["ref"] == ref and linked["name"] == "rest"
    listed = get_json(workbench.base, "/catalog.json")["scenes"]
    assert [(s["name"], s["source"]["ok"]) for s in listed] == [("graze", True), ("rest", True)]


def test_assigning_an_animation_makes_the_slots_and_fills_what_they_leave_blank(workbench):
    files = _built_files(workbench)
    _, character, t = enemy(workbench)

    status, answer = post_json(
        workbench.base,
        "/catalog/animations/assign",
        {
            "entry_id": files["animation"],
            "character_id": character,
            "anim_type_id": t["idle"],
            "directions": ["left", "right"],
        },
    )

    assert status == 200, answer
    slots = answer["animations"]
    assert [s["direction"] for s in slots] == ["left", "right"]
    assert {s["anim_ref"] for s in slots} == {files["animation"]} and {
        s["sheet_ref"] for s in slots
    } == {None}
    assert slots[0]["frames"] == 3 and slots[0]["fps"] == 8 and slots[0]["frame_w"]
    assert slots[0]["source"]["ref"] == "deer-walk" and slots[0]["status"] == "planned"


def test_assigning_to_an_anim_type_the_template_lacks_requires_it_and_a_sheet_goes_in_as_the_sheet(
    workbench,
):
    files = _built_files(workbench)
    _, character, t = enemy(workbench)

    post_json(
        workbench.base,
        "/catalog/animations/assign",
        {
            "entry_id": files["sheet"],
            "character_id": character,
            "anim_type_id": t["walk"],
            "directions": ["left"],
        },
    )

    data = get_json(workbench.base, "/catalog.json")
    imp = next(c for c in data["characters"] if c["id"] == character)
    assert imp["extras"] == {t["walk"]: "add"}
    assert [(a["direction"], a["sheet_ref"]) for a in data["animations"]] == [
        ("left", files["sheet"])
    ]


def test_a_slot_pointing_at_another_file_is_kept_unless_replace_is_on(workbench):
    files = _built_files(workbench)
    _, character, t = enemy(workbench)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "direction": "left",
            "anim_ref": "older1",
        },
    )
    body = {
        "entry_id": files["animation"],
        "character_id": character,
        "anim_type_id": t["idle"],
        "directions": ["left", "right"],
    }

    status, answer = post_json(workbench.base, "/catalog/animations/assign", body)
    assert (status, answer["code"]) == (409, "catalog.slot_taken")
    assert answer["params"] == {"slots": "left", "count": 1, "what": "animation"}
    assert len(get_json(workbench.base, "/catalog.json")["animations"]) == 1

    _, answer = post_json(workbench.base, "/catalog/animations/assign", {**body, "replace": True})
    assert {s["anim_ref"] for s in answer["animations"]} == {files["animation"]}


def test_an_assignment_is_refused_in_words(workbench):
    files = _built_files(workbench)
    _, character, t = enemy(workbench)
    for body, code, why in (
        (
            {"entry_id": "nope", "character_id": character, "anim_type_id": t["idle"]},
            404,
            "no library entry nope",
        ),
        ({"entry_id": files["sheet"], "anim_type_id": t["idle"]}, 400, "a character or an asset"),
        (
            {
                "entry_id": files["sheet"],
                "character_id": character,
                "anim_type_id": t["idle"],
                "use": "still",
            },
            400,
            "only a sheet or an animation",
        ),
        (
            {
                "entry_id": files["sheet"],
                "character_id": character,
                "anim_type_id": t["idle"],
                "directions": ["up"],
            },
            400,
            "is not one",
        ),
    ):
        status, answer = post_json(workbench.base, "/catalog/animations/assign", body)
        assert status == code and why in answer["message"], (body, answer)


def test_a_sheet_is_assigned_with_one_of_its_animations_and_the_slot_reads_its_frames(workbench):
    files = _built_files(workbench)
    post_json(workbench.base, "/build/animate/save", {"name": "slow", "knobs": {"fps": 4}})
    _, character, t = enemy(workbench)

    listed = get_json(workbench.base, f"/catalog/sheet-animations?entry_id={files['sheet']}")[
        "animations"
    ]
    assert [(a["name"], a["count"], a["ms"], a["loop"]) for a in listed] == [
        ("anim", 3, 375, 0),
        ("slow", 3, 750, 0),
    ]

    body = {
        "entry_id": files["sheet"],
        "character_id": character,
        "anim_type_id": t["walk"],
        "directions": ["left"],
        "animation": "slow",
    }
    status, answer = post_json(workbench.base, "/catalog/animations/assign", body)
    assert status == 200, answer
    slot = answer["animations"][0]
    assert (slot["sheet_ref"], slot["anim_name"], slot["frames"], slot["fps"]) == (
        files["sheet"],
        "slow",
        3,
        4,
    )
    assert _slot(workbench, slot["id"])["anim_name_ok"] is True

    # Another animation of the same sheet is another link: asked about, then replaced.
    status, answer = post_json(
        workbench.base, "/catalog/animations/assign", {**body, "animation": "anim"}
    )
    assert (status, answer["code"]) == (409, "catalog.slot_taken")
    assert answer["params"] == {"slots": "left", "count": 1, "what": "sheet"}
    _, answer = post_json(
        workbench.base, "/catalog/animations/assign", {**body, "animation": "anim", "replace": True}
    )
    assert answer["animations"][0]["anim_name"] == "anim"


def test_a_read_of_the_catalog_reads_the_library_the_catalog_and_a_shared_sheet_once(
    workbench, monkeypatch
):
    from asset_workbench import gallery
    from asset_workbench.catalog.repository import CatalogRepository
    from asset_workbench.services.gallery_service import GalleryService

    files = _built_files(workbench)
    _, character, t = enemy(workbench)
    body = {
        "entry_id": files["sheet"],
        "character_id": character,
        "anim_type_id": t["idle"],
        "directions": ["left", "right"],
        "animation": "anim",
    }
    status, answer = post_json(workbench.base, "/catalog/animations/assign", body)
    assert status == 200, answer

    seen = []

    def counted(owner, name, what):
        real = getattr(owner, name)

        def call(*args, **kwargs):
            seen.append(what)
            return real(*args, **kwargs)

        monkeypatch.setattr(owner, name, call)

    counted(GalleryService, "entries", "library")
    counted(CatalogRepository, "load", "catalog")
    counted(gallery, "read_json", "atlas")

    data = get_json(workbench.base, "/catalog.json")

    slots = [s for s in data["animations"] if s.get("sheet_ref") == files["sheet"]]
    assert len(slots) == 2
    assert all(s["sheet_ok"] and s["anim_name_ok"] and s["draw"]["frames"] for s in slots)
    assert data["summary"]["characters"] == 1
    assert sorted(seen) == ["atlas", "catalog", "library"]


def test_what_a_library_entry_plays_is_read_by_its_id(workbench):
    files = _built_files(workbench)
    post_json(workbench.base, "/build/animate/save", {"name": "slow", "knobs": {"fps": 4}})

    def played(entry_id, animation=None):
        asked = f"/catalog/played?entry_id={entry_id}"
        return get_json(workbench.base, asked + (f"&animation={animation}" if animation else ""))

    # A sheet plays the animation asked for; its first when none, or one it has not, is.
    sheet = played(files["sheet"])
    assert (sheet["kind"], sheet["animation"], sheet["frames"]) == ("sheet", "anim", 3)
    assert [a["name"] for a in sheet["animations"]] == ["anim", "slow"]
    assert sheet["draw"]["image"] == f"/games/cli/library/image/{files['sheet']}"
    assert len(sheet["draw"]["frames"]) == 3 and sheet["draw"]["durations"] == [125] * 3
    slow = played(files["sheet"], "slow")
    assert slow["animation"] == "slow" and slow["draw"]["durations"] == [250] * 3
    assert played(files["sheet"], "gone")["animation"] == "anim"
    # Where it is changed: the set it was saved from.
    assert sheet["made_on"]["set"] == "deer-walk"
    assert Path(sheet["made_on"]["project_path"]).resolve() == Path(workbench.project).resolve()

    # An animation file plays from its own url: its frames are counted, nothing is cut.
    anim = played(files["animation"])
    assert (anim["kind"], anim["frames"], anim["draw"], anim["animations"]) == (
        "animation",
        3,
        None,
        [],
    )
    assert anim["made_on"]["set"] == "deer-walk"

    # A still plays nothing, and an entry that is gone is missing.
    image = render(workbench, count=1)[0]
    post_json(workbench.base, "/assets/state", {"ids": [image["id"]], "state": "kept"})
    entries = get_json(workbench.base, "/library.json")["entries"]
    still = next(e["id"] for e in entries if e["kind"] == "still")
    assert played(still) == {
        "kind": "still",
        "frames": 0,
        "animations": [],
        "animation": None,
        "draw": None,
    }
    assert raw_status(workbench.base, "/catalog/played?entry_id=nope") == 404


def test_a_recipe_puts_what_animate_made_and_what_pack_made_into_the_catalog(workbench):
    files = _built_files(workbench)
    _, character, t = enemy(workbench)
    # What the two steps answer (features/frames/recipe_steps.py).
    made = {
        "idle": {
            "set": "deer-walk",
            "name": "anim",
            "file": "deer-walk.anim.gif",
            "entry": files["animation"],
        },
        "walk": {
            "set": "deer-walk",
            "sheet": "deer-walk.png",
            "atlas": "deer-walk.json",
            "entry": files["sheet"],
        },
    }
    games = GameDatabase(shared(workbench.home / FILENAME))
    ctx = SimpleNamespace(
        studio=SimpleNamespace(folder=workbench.project),
        app=SimpleNamespace(gallery=GalleryService(games)),
        check=lambda: None,
    )

    for kind, answer in made.items():
        said = {"made": answer, "character_id": character, "anim_type_id": t[kind]}
        recipe_steps.assign(ctx, {**said, "directions": ["left"], "replace": False})

    slots = {s["anim_type_id"]: s for s in get_json(workbench.base, "/catalog.json")["animations"]}
    idle, walk = slots[t["idle"]], slots[t["walk"]]
    assert (idle["anim_ref"], idle["anim_name"]) == (files["animation"], None)
    # A sheet with none named is its first animation.
    assert (walk["sheet_ref"], walk["anim_name"]) == (files["sheet"], "anim")


def test_a_sheet_animation_assigned_is_refused_in_words(workbench):
    files = _built_files(workbench)
    _, character, t = enemy(workbench)
    body = {"character_id": character, "anim_type_id": t["walk"], "entry_id": files["sheet"]}
    status, answer = post_json(
        workbench.base, "/catalog/animations/assign", {**body, "animation": "run"}
    )
    assert status == 400 and "no animation called 'run'" in answer["message"], answer
    try:
        get_json(workbench.base, f"/catalog/sheet-animations?entry_id={files['animation']}")
        raise AssertionError("it should refuse")
    except urllib.error.HTTPError as error:
        assert (
            error.code == 400
            and "only a sheet has animations" in json.loads(error.read())["message"]
        )


def test_a_slot_follows_its_animation_s_rename_and_says_when_the_sheet_lost_it(workbench):
    slot_id = _built_slot(workbench)
    post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    save_animation(workbench.base)
    assert _slot(workbench, slot_id)["anim_name"] == "anim"

    post_json(
        workbench.base,
        "/build/animate/save",
        {"name": "idle", "previous": "anim", "knobs": {"fps": 8}},
    )
    slot = _slot(workbench, slot_id)
    assert slot["anim_name"] == "idle" and slot["anim_name_ok"] is True

    post_json(workbench.base, "/build/animate/remove", {"name": "idle"})
    slot = _slot(workbench, slot_id)
    assert slot["anim_name"] == "idle" and slot["anim_name_ok"] is False
    assert slot["source"]["stages"]["animation"] is False
