"""The game export of a character with variations, through the route: a variation's own sheets go
under its base in a folder of its own, what it follows is not written twice, what it does not
need is left out, and the manifest groups the family while a lone character keeps its shape."""

from __future__ import annotations

import json
import re

from catalog.test_catalog_routes import _walker_set, types
from conftest import post_json

from asset_workbench.features.catalog.exports import marks


def _animate(wb, character, anim_type, frameset):
    status, saved = post_json(
        wb.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": anim_type,
            "status": "approved",
            "source": {"kind": "frameset", "ref": frameset, "project": str(wb.project)},
        },
    )
    assert status == 200, saved


def _family(wb, tmp_path):
    """Snow Fox (idle, walk), its variations Ice (its own walk, idle followed) and Ash (idle not
    needed, walk followed), and Moth (idle) with none."""
    for name in ("idle-set", "walk-set", "ice-walk-set"):
        _walker_set(wb, tmp_path, [40, 40, 40], name=name)
    t = types(wb)
    _, template = post_json(
        wb.base,
        "/catalog/templates/save",
        {"name": "Walker", "anim_type_ids": [t["idle"], t["walk"]]},
    )
    characters = {}
    for name in ("Snow Fox", "Moth"):
        _, made = post_json(
            wb.base,
            "/catalog/characters/save",
            {"name": name, "role": "npc", "directions": 1, "template_id": template["id"]},
        )
        characters[name] = made["id"]
    fox, moth = characters["Snow Fox"], characters["Moth"]
    _animate(wb, fox, t["idle"], "idle-set")
    _animate(wb, fox, t["walk"], "walk-set")
    _animate(wb, moth, t["idle"], "idle-set")
    _, ice = post_json(wb.base, "/catalog/characters/variation", {"base_id": fox, "name": "Ice"})
    _, ash = post_json(wb.base, "/catalog/characters/variation", {"base_id": fox, "name": "Ash"})
    _animate(wb, ice["id"], t["walk"], "ice-walk-set")
    status, _ = post_json(
        wb.base,
        "/catalog/requirements/set",
        {"character_id": ash["id"], "anim_type_id": t["idle"], "mode": "remove"},
    )
    assert status == 200


def _export(wb, game, **body):
    game.mkdir()
    status, done = post_json(
        wb.base, "/catalog/export/game", {"engine": "plain", "folder": str(game), **body}
    )
    assert status == 200, done
    return done, json.loads((game / "assets.json").read_text(encoding="utf-8"))


def _sheets(done):
    return sorted(f for row in done["written"] for f in row["files"] if f.endswith(".png"))


def test_a_variation_is_exported_under_its_base_and_the_manifest_groups_the_family(
    workbench, tmp_path
):
    _family(workbench, tmp_path)

    done, manifest = _export(workbench, tmp_path / "game")

    # Ice's own walk in a folder of its own; what Ice and Ash follow is the base's, written once.
    assert _sheets(done) == [
        "moth/idle.png",
        "snow_fox/base/idle.png",
        "snow_fox/base/walk.png",
        "snow_fox/ice/walk.png",
    ]
    assert (tmp_path / "game" / "snow_fox" / "ice" / "walk.png").is_file()
    fox = manifest["snow_fox"]
    assert fox["base"] == "base"
    assert fox["idle"]["default"]["sheet"] == "snow_fox/base/idle.png"
    ice = fox["variations"]["ice"]
    assert ice["own"]["walk"]["default"]["sheet"] == "snow_fox/ice/walk.png"
    assert ice["follows"]["idle"]["default"]["sheet"] == "snow_fox/base/idle.png"
    ash = fox["variations"]["ash"]
    assert "idle" not in ash.get("follows", {}) and "idle" not in ash.get("own", {})
    # A lone character keeps the shape it always had.
    assert manifest["moth"] == {"idle": {"default": manifest["moth"]["idle"]["default"]}}
    assert manifest["moth"]["idle"]["default"]["sheet"] == "moth/idle.png"


def test_unity_sheets_of_the_same_name_get_guids_of_their_own(workbench, tmp_path):
    _family(workbench, tmp_path)

    done, _ = _export(workbench, tmp_path / "game", engine="unity")

    metas = [f for row in done["written"] for f in row["files"] if f.endswith(".png.meta")]
    assert "moth/idle.png.meta" in metas and "snow_fox/base/idle.png.meta" in metas
    texts = [(tmp_path / "game" / f).read_text(encoding="utf-8") for f in metas]
    guids = [re.search(r"^guid: (\w+)$", text, re.M).group(1) for text in texts]
    assert len(metas) == 4 and len(set(guids)) == 4


def test_a_copy_of_what_a_variation_follows_says_whose_sheet_it_is(workbench, tmp_path):
    _family(workbench, tmp_path)

    done, _ = _export(workbench, tmp_path / "game", write_followed=True)

    assert "snow_fox/ice/idle.png" in _sheets(done) and "snow_fox/ash/walk.png" in _sheets(done)
    for ending in ("png", "json"):
        base = marks.read(tmp_path / "game" / "snow_fox" / "base" / f"idle.{ending}")
        assert base["animation"]
        assert marks.read(tmp_path / "game" / "snow_fox" / "ice" / f"idle.{ending}") == base


def test_base_only_leaves_a_variation_s_own_sheets_out(workbench, tmp_path):
    _family(workbench, tmp_path)

    done, manifest = _export(workbench, tmp_path / "game", variations="base_only")

    assert "snow_fox/ice/walk.png" not in _sheets(done)
    assert not (tmp_path / "game" / "snow_fox" / "ice").exists()
    assert manifest["snow_fox"]["idle"]["default"]["sheet"].startswith("snow_fox/")
