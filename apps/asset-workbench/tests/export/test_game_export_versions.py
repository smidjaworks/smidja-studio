"""Which version of a frame set reaches the game: what the slot's sheet plays, else the version its
link names, else the set's current one; planned, exported and synced from the same frames."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from catalog.test_catalog_routes import _walker_set, enemy
from conftest import get_json, post_json, save_animation
from PIL import Image

from export.test_game_export import _game
from export.test_godot_sync import _godot, _open
from sprite_workbench import anchors


def _walk(wb, tmp_path, project=None, **source):
    """Moss Imp's idle, approved, of the set *walk*: six frames of 40 px."""
    _walker_set(wb, tmp_path, [40] * 6, name="walk")
    _, character, t = enemy(wb, directions=1)
    link = {"kind": "frameset", "ref": "walk", "project": str(project or wb.project), **source}
    slot = {"character_id": character, "anim_type_id": t["idle"], "status": "approved"}
    _, saved = post_json(wb.base, "/catalog/animations/save", {**slot, "source": link})
    return character, saved["animations"][0]["id"]


def _picked(wb, *indices) -> Path:
    """The open set's next version, of these frames; its folder."""
    status, picked = post_json(wb.base, "/build/pick/save", {"indices": list(indices)})
    assert status == 200, picked
    return Path(picked["output"])


def _sheet(wb, name="stride"):
    """The open set's sheet saved as it is now, with one animation."""
    status, saved = post_json(wb.base, "/build/pack/save", {"mode": "grid"})
    assert status == 200, saved
    assert save_animation(wb.base, fps=4, name=name)[0] == 200


def _planned(wb, **body):
    (row,) = post_json(wb.base, "/catalog/export/game/plan", body)[1]["rows"]
    return row


def _exported(wb, game, **body):
    status, done = post_json(
        wb.base, "/catalog/export/game", {"folder": str(game), "conflicts": "replace", **body}
    )
    assert status == 200, done
    return done


def _atlas(game):
    return json.loads((game / "moss_imp" / "idle.json").read_text(encoding="utf-8"))


def test_the_frames_a_set_is_at_are_planned_and_exported_with_their_pivots(workbench, tmp_path):
    _walk(workbench, tmp_path)
    second = _picked(workbench, 0, 2, 4)
    marks = {"version": 1, "points": [], "frames": {"frame_000": {"pivot": [30, 60]}}}
    anchors.write(second, marks)
    game = _game(tmp_path)

    row = _planned(workbench)
    _exported(workbench, game)

    assert (row["frames"], row["size"], Path(row["folder"])) == (3, "3 × 64 px", second)
    atlas = _atlas(game)
    assert len(atlas["frames"]) == 3 and atlas["frames"][0]["data"]["pivot"] == [30, 60]
    entry = json.loads((game / "assets.json").read_text(encoding="utf-8"))["moss_imp"]["idle"]
    assert (entry["default"]["frames"], entry["default"]["pivot"]) == (3, [30, 60])


def test_a_slot_at_a_version_exports_that_one_and_only_it_is_held_back_once_it_is_gone(
    workbench, tmp_path
):
    character, slot = _walk(workbench, tmp_path)
    second = _picked(workbench, 0, 2, 4)
    link = {"kind": "frameset", "ref": "walk", "project": str(workbench.project)}
    asked = {"id": slot, "source": {**link, "version": 2}}
    post_json(workbench.base, "/catalog/animations/save", asked)
    post_json(workbench.base, "/framesets/versions/1/current", {})
    _picked(workbench, 0, 1)
    assert _planned(workbench)["frames"] == 3

    shutil.rmtree(second)
    types = {t["name"]: t["id"] for t in get_json(workbench.base, "/catalog.json")["anim_types"]}
    other = {"character_id": character, "anim_type_id": types["walk"], "status": "approved"}
    post_json(workbench.base, "/catalog/animations/save", {**other, "source": link})
    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {})
    rows = {r["id"]: r for r in plan["rows"]}

    gone = rows["moss_imp/idle"]
    assert not gone["exportable"] and not gone["on"]
    assert gone["said"] == {"state": "version_gone", "params": {"version": 2}}
    assert rows["moss_imp/walk"]["on"] and rows["moss_imp/walk"]["frames"] == 2


def test_an_animation_goes_out_with_the_frames_its_sheet_was_packed_from(workbench, tmp_path):
    _walk(workbench, tmp_path)
    status, made = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "sequence", "sequence": {"frames": "5,3,5,1"}},
    )
    assert status == 200, made
    _sheet(workbench)
    # The set goes on; its sheet is not saved again, so it still plays the four.
    post_json(
        workbench.base, "/build/frames/derive", {"op": "sequence", "sequence": {"frames": "0,1"}}
    )
    game = _game(tmp_path)

    row = _planned(workbench)
    _exported(workbench, game)

    assert row["sheet_animation"]["name"] == "stride"
    assert (row["frames"], row["frames_played"], row["fps"]) == (4, 4, 4)
    atlas = _atlas(game)
    assert len(atlas["frames"]) == 4
    assert [(a["frames"], a["durations"]) for a in atlas["animations"]] == [
        ([0, 1, 2, 3], [250] * 4)
    ]


def test_an_animation_that_is_not_found_is_held_back_and_never_every_frame_unsaid(
    workbench, tmp_path
):
    _, slot = _walk(workbench, tmp_path)
    _sheet(workbench)
    asked = {"id": slot, "anim_name": "hop"}
    assert post_json(workbench.base, "/catalog/animations/save", asked)[0] == 200
    game = _game(tmp_path)

    row = _planned(workbench)
    done = _exported(workbench, game)

    assert not row["on"] and row["exportable"] and "sheet_animation" not in row
    assert row["said"]["state"] == row["said"]["note"] == "animation_gone"
    assert row["said"]["params"]["name"] == "hop"
    assert done["written"] == [] and list(game.iterdir()) == []
    # Ticked by hand, it is written with every frame, as it says.
    assert _exported(workbench, game, only=[slot])["written"]
    assert len(_atlas(game)["animations"][0]["frames"]) == 6


def test_a_set_from_before_versions_exports_its_cutouts_and_is_not_read_in(workbench, tmp_path):
    _walk(workbench, tmp_path)
    out = workbench.project / "out"
    shutil.rmtree(out / "versions" / "walk", ignore_errors=True)
    for stage in ("picked", "cutouts"):
        (out / stage / "walk").mkdir(parents=True)
    for name in ("frame_000.png", "frame_002.png"):
        shutil.copy2(workbench.project / "frames" / "walk" / name, out / "picked" / "walk" / name)
        Image.new("RGBA", (64, 32), (9, 9, 9, 255)).save(out / "cutouts" / "walk" / name)

    row = _planned(workbench)

    assert row["size"] == "2 × 32 px" and Path(row["folder"]) == out / "cutouts" / "walk"
    assert not (out / "versions" / "walk").exists()


def test_a_sync_writes_the_frames_a_set_is_at(bare_workbench, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _walk(bare_workbench, tmp_path, project=folder / "smidja")
    assert post_json(bare_workbench.base, "/catalog/export/godot", {})[0] == 200
    art = folder / "art"
    assert len(_atlas(art)["frames"]) == 6

    _picked(bare_workbench, 0, 2, 4)
    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})
    status, done = post_json(bare_workbench.base, "/catalog/export/godot", {})

    assert status == 200 and plan["counts"]["update"] == 4, done
    assert len(_atlas(art)["frames"]) == 3
