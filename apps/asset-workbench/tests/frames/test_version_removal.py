"""Removing a set's versions (sets and characters canvas 2026-11-23, D1 and D2): what holds a
version besides the set (a sheet, a catalog link, the library), the routes that size and remove
them, and the disk place's rule keeping each set's newest few."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import get_answer, get_json, make_set, post_json
from PIL import Image

from asset_workbench import frameset
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.features.core import prune
from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.version_holds import holds
from asset_workbench.set_rows import SetRows


def versioned(folder: Path, name: str = "walk", picks: int = 4) -> Path:
    """The set ``name`` with ``picks`` pick saves after its own frames: v2 .. v<picks + 1>, the
    newest the current. Answers the output root."""
    from sprite_workbench import Workbench

    make_set(folder, name, count=4)
    out = folder / "out"
    bench = Workbench(frameset.set_path(folder, name), output_root=out)
    for at in range(picks):
        bench.pick.save([at % 4])
        bench.note_saved_picks()
    return out


def sheet_from(out: Path, name: str, version: int) -> None:
    """The set's own sheet, packed from its version ``version`` (the atlas names that folder)."""
    sheets = out / "sheets"
    sheets.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (8, 8)).save(sheets / f"{name}.png")
    atlas = {"source": {"dir": f"../versions/{name}/{version}"}, "frames": []}
    (sheets / f"{name}.json").write_text(json.dumps(atlas), encoding="utf-8")


def portrait_at(folder: Path, name: str, version: int) -> None:
    """A character Fox whose portrait is the set ``name`` at ``version``."""
    link = {"kind": "frameset", "ref": name, "project": str(folder), "version": version}
    with for_project(folder).writing() as session:
        CatalogService(CatalogRepository(session)).save_character({"name": "Fox", "portrait": link})


def test_a_sheet_and_a_link_hold_the_versions_they_name(tmp_path):
    folder = tmp_path / "forest"
    out = versioned(folder)
    with for_project(folder).writing():
        pass  # the game's catalog file, so its sets are rows (listing makes none)
    SetRows(folder).adopt(frameset.list_sets(folder))
    assert SetRows(folder).id_of("walk")
    set_id = SetRows(folder).id_of("walk")
    sheet_from(out, "walk", 3)
    portrait_at(folder, "walk", 2)

    held = holds(folder, out, "walk", set_id)

    assert held == {3: {"why": "sheet", "name": "walk"}, 2: {"why": "link", "name": "Fox"}}


def test_the_versions_rule_keeps_each_sets_newest_few_after_the_ones_in_use(tmp_path):
    folder = tmp_path / "forest"
    out = versioned(folder)  # v1 .. v5, v5 the current
    sets = frameset.list_sets(folder)

    def scanned(keep: int, held=None) -> dict[str, tuple[str, ...]]:
        target = prune.Target(
            folder=folder,
            output_root=out,
            sets=sets,
            knobs={"keep": keep},
            holds=lambda _name: held or {},
        )
        return {c.key: c.parts for c in prune.scan(target)[prune.VERSIONS_RULE]}

    # Not built into anything, and still offered: every set's older versions.
    assert scanned(0) == {"walk": ("v4", "v3", "v2")}
    assert scanned(2) == {"walk": ("v2",)}
    assert scanned(3) == {}
    assert scanned(1, {4: {"why": "sheet", "name": "walk"}}) == {"walk": ("v2",)}

    target = prune.Target(folder=folder, output_root=out, sets=sets, knobs={"keep": 1})
    prune.prune(target, prune.VERSIONS_RULE, ["walk"], remove_set=lambda _name: None)
    held = json.loads((out / "versions" / "walk" / "versions.json").read_text(encoding="utf-8"))
    assert sorted(v["n"] for v in held["versions"]) == [1, 4, 5]
    assert held["last"] == 5 and not (out / "versions" / "walk" / "2").exists()


def opened(base, folder: Path) -> str:
    pid = post_json(base, "/projects/add", {"path": str(folder)})[1]["id"]
    post_json(base, "/projects/open", {"id": pid})
    return str(folder)


def test_the_routes_size_the_versions_and_refuse_one_in_use(bare_workbench, tmp_path):
    folder = tmp_path / "forest"
    out = versioned(folder)
    sheet_from(out, "walk", 3)
    project = opened(bare_workbench.base, folder)
    where = f"?project={project}&name=walk"

    space = get_json(bare_workbench.base, "/framesets/versions/space" + where)

    kept = {row["n"]: row["kept"] for row in space["versions"]}
    assert kept == {
        5: {"why": "current"},
        4: None,
        3: {"why": "sheet", "name": "walk"},
        2: None,
        1: {"why": "first"},
    }
    assert space["removable"] > 0
    status, refused = post_json(
        bare_workbench.base, "/framesets/versions/forget" + where, {"numbers": [2, 3]}
    )
    assert status == 409 and refused["code"] == "versions.in_use"
    status, answer = post_json(
        bare_workbench.base, "/framesets/versions/forget" + where, {"numbers": [2, 4]}
    )
    assert status == 200 and [v["n"] for v in answer["versions"]] == [5, 3, 1]

    # The open set says the same through its own routes.
    post_json(bare_workbench.base, "/build/frames/open", {"name": "walk"})
    status, own = get_answer(bare_workbench.base, "/build/versions/space.json")
    assert status == 200 and [row["n"] for row in own["versions"]] == [5, 3, 1]
    status, refused = post_json(bare_workbench.base, "/build/versions/forget", {"numbers": [3]})
    assert status == 409 and refused["code"] == "versions.in_use"


def test_the_plan_carries_the_knob_and_what_each_set_loses(bare_workbench, tmp_path):
    folder = tmp_path / "forest"
    versioned(folder)
    opened(bare_workbench.base, folder)

    plan = get_json(bare_workbench.base, "/disk/prune-plan?keep=1")
    rule = next(r for r in plan["rules"] if r["id"] == prune.VERSIONS_RULE)
    kept_all = get_json(bare_workbench.base, "/disk/prune-plan?keep=9")
    still = next(r for r in kept_all["rules"] if r["id"] == prune.VERSIONS_RULE)

    assert rule["knob"] == {"id": "keep", "default": 2, "low": 0, "high": 99}
    (item,) = rule["items"]
    assert item["parts"] == ["v3", "v2"] and item["of"] == 5
    # Nothing found, the rule stays listed so its knob can be set back.
    assert still["count"] == 0 and still["items"] == []
    status, answer = post_json(
        bare_workbench.base,
        "/disk/prune",
        {
            "items": [{"project": str(folder), "rule": prune.VERSIONS_RULE, "key": "walk"}],
            "knobs": {"keep": 1},
        },
    )
    assert status == 200 and answer["freed"] == item["bytes"]
    assert not (folder / "out" / "versions" / "walk" / "2").exists()
    assert (folder / "out" / "versions" / "walk" / "4").is_dir()


def test_a_take_that_replaces_forgets_the_current_unless_a_sheet_holds_it(bare_workbench, tmp_path):
    # TODO canvas 2026-11-24, 3A: replace = the next version, then the one current before forgotten.
    folder = tmp_path / "forest"
    out = versioned(folder)  # v1 .. v5, v5 the current
    sheet_from(out, "walk", 5)
    opened(bare_workbench.base, folder)
    post_json(bare_workbench.base, "/build/frames/open", {"name": "walk"})
    take = {"op": "resize", "size": {"width": 4, "height": 4, "resample": "nearest"}}

    status, held = post_json(bare_workbench.base, "/build/frames/derive", {**take, "replace": True})
    assert status == 200, held
    assert held["version"]["n"] == 6
    assert held["replaced"] == {"n": 5, "kept": {"why": "sheet", "name": "walk"}}

    status, gone = post_json(bare_workbench.base, "/build/frames/derive", {**take, "replace": True})
    assert status == 200, gone
    assert gone["replaced"] == {"n": 6, "kept": None} and gone["version"]["replaced"] == 6
    assert not (out / "versions" / "walk" / "6").exists()

    status, plain = post_json(bare_workbench.base, "/build/frames/derive", take)
    versions = get_json(bare_workbench.base, "/build/versions.json")
    assert plain["version"]["n"] == 8 and plain["replaced"] is None
    assert [v["n"] for v in versions["versions"]] == [8, 7, 5, 4, 3, 2, 1]
