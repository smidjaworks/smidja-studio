"""The disk place: what each rule finds to prune, deleting only that, and the routes over them."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import get_json, open_game, post_json
from PIL import Image

from asset_workbench import frameset
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.features.core import prune
from asset_workbench.services.catalog_database import for_project
from frames.test_framesets_place import make_set


def _picture(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (8, 8), (200, 40, 40, 255)).save(path)
    return path


def game(folder: Path) -> Path:
    """walk was built into a sheet (its picks and cutouts can go), run was only picked (they
    stay), raw was copied to raw-copy (raw is the way back), and compose drew walk and a set
    that is gone."""
    make_set(folder, "walk")
    make_set(folder, "run")
    make_set(folder, "raw")
    frameset.duplicate_set(folder, "raw", "raw-copy")
    out = folder / "out"
    for stage in ("picked", "cutouts"):
        _picture(out / stage / "walk" / "frame_000.png")
    _picture(out / "picked" / "run" / "frame_000.png")
    _picture(out / "sheets" / "walk.png")
    _picture(out / "compose" / "walk-drawn" / "f0.png")
    _picture(out / "compose" / "gone-drawn" / "f0.png")
    return folder


def target(folder: Path, **over) -> prune.Target:
    return prune.Target(
        folder=folder, output_root=folder / "out", sets=frameset.list_sets(folder), **over
    )


def found(t: prune.Target) -> dict[str, dict[str, str | None]]:
    """Each rule's keys and the set each belongs to."""
    return {rule: {c.key: c.set for c in cands} for rule, cands in prune.scan(t).items()}


def test_each_rule_finds_only_what_can_be_made_again(tmp_path):
    folder = game(tmp_path / "forest")

    assert found(target(folder)) == {
        "compose-cache": {"gone": None, "walk": "walk"},
        "thumbnails": {},
        "built-versions": {"walk": "walk"},
        "built-cutouts": {"walk": "walk"},
        "source-sets": {"raw": "raw"},
        "board-pictures": {},
        "board-vectors": {},
        "voice-recordings": {},
        "sound-takes": {},
    }
    (raw,) = prune.scan(target(folder))["source-sets"]
    assert raw.whole and raw.bytes > 0


def test_a_sheet_started_from_a_set_by_its_id_counts_as_built(tmp_path):
    # Since ADR 0007 a sheet of a name of its own records its set by id in sheets.json; prune read
    # it by the set's name only, so run's sheet went unseen and its cutouts were kept.
    from asset_workbench.services import sheets

    folder = game(tmp_path / "forest")
    out = folder / "out"
    _picture(out / "cutouts" / "run" / "frame_000.png")
    _picture(out / "sheets" / "hero.png")
    sheets.record_owner(out, "hero", "id-run")

    assert "run" not in found(target(folder))["built-cutouts"]
    assert found(target(folder, ids={"run": "id-run"}))["built-cutouts"] == {
        "walk": "walk",
        "run": "run",
    }


@pytest.mark.parametrize("kept", [".edit/frame_000.json", "anchors.json"])
def test_cutouts_holding_hand_work_or_hand_placed_points_are_not_offered(tmp_path, kept):
    """Edit's kept work, and points placed by hand in a folder with no kept work (saved before
    it was kept, or written by the command line), are not a background-removal run away."""
    folder = game(tmp_path / "forest")
    held = folder / "out" / "cutouts" / "walk" / kept
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text("{}", encoding="utf-8")

    rules = found(target(folder))

    assert rules["built-cutouts"] == {}
    assert rules["built-versions"] == {"walk": "walk"}


def test_the_kept_thumbnails_are_offered_whole_and_safe(tmp_path):
    folder = game(tmp_path / "forest")
    thumbs = folder / ".asset-workbench" / "thumbs" / "ab"
    thumbs.mkdir(parents=True)
    (thumbs / "ab12").write_bytes(b"x" * 10)

    (found_thumbs,) = prune.scan(target(folder))["thumbnails"]
    gone = prune.prune(target(folder), "thumbnails", ["thumbs"], remove_set=pytest.fail)

    assert found_thumbs.bytes == 10 and found_thumbs.set is None
    assert [g["key"] for g in gone] == ["thumbs"]
    assert not thumbs.parent.exists()


def test_a_source_set_in_use_or_open_is_not_offered(tmp_path):
    folder = game(tmp_path / "forest")

    assert found(target(folder, used={"raw": ["fox · idle"]}))["source-sets"] == {}
    assert found(target(folder, active="raw"))["source-sets"] == {}


def test_what_a_prune_could_free_is_told_per_set(tmp_path):
    by_set = prune.prunable_by_set(target(game(tmp_path / "forest")))

    assert sorted(by_set) == ["raw", "walk"]
    assert [(r["rule"], r["risk"]) for r in by_set["walk"]] == [
        ("compose-cache", "safe"),
        ("built-versions", "safe"),
        ("built-cutouts", "costly"),
    ]
    assert all(r["bytes"] > 0 for rows in by_set.values() for r in rows)


def test_a_prune_deletes_the_keys_asked_for_and_leaves_a_key_no_rule_finds(tmp_path):
    folder = game(tmp_path / "forest")
    out = folder / "out"

    gone = prune.prune(target(folder), "compose-cache", ["gone", "nowhere"], remove_set=pytest.fail)

    assert [(g["key"], g["set"]) for g in gone] == [("gone", None)]
    assert not (out / "compose" / "gone-drawn").exists()
    assert (out / "compose" / "walk-drawn").is_dir()

    prune.prune(target(folder), "built-versions", ["walk", "run"], remove_set=pytest.fail)
    assert not (out / "picked" / "walk").exists() and (out / "picked" / "run").is_dir()
    assert (out / "cutouts" / "walk").is_dir() and (out / "sheets" / "walk.png").is_file()


def test_a_whole_set_goes_through_the_hosts_remove(tmp_path):
    removed = []

    gone = prune.prune(
        target(game(tmp_path / "forest")), "source-sets", ["raw"], remove_set=removed.append
    )

    assert removed == ["raw"] and gone[0]["set"] == "raw"


def test_a_rule_that_reaches_outside_the_project_deletes_nothing(tmp_path, monkeypatch):
    folder = game(tmp_path / "forest")
    outside = _picture(tmp_path / "elsewhere" / "keep.png")
    monkeypatch.setattr(prune, "RULES", list(prune.RULES))

    @prune.rule("stray", "Stray", "Reaches out.", "safe")
    def stray(t):
        return [prune.Candidate("x", None, (t.output_root / "sheets" / "walk.png", outside), 1)]

    with pytest.raises(ValueError, match="outside the project"):
        prune.prune(target(folder), "stray", ["x"], remove_set=pytest.fail)
    assert outside.is_file() and (folder / "out" / "sheets" / "walk.png").is_file()


def test_the_project_folder_itself_is_never_inside_it(tmp_path):
    t = target(game(tmp_path / "forest"))

    assert prune._inside(t, t.folder / "frames")
    assert not prune._inside(t, t.folder) and not prune._inside(t, t.output_root)


def test_a_rule_is_registered_once_with_a_known_risk(monkeypatch):
    monkeypatch.setattr(prune, "RULES", list(prune.RULES))

    with pytest.raises(ValueError, match="already registered"):
        prune.rule("built-versions", "again", "", "safe")
    with pytest.raises(ValueError, match="risk"):
        prune.rule("new", "new", "", "risky")
    with pytest.raises(KeyError):
        prune.prune(
            prune.Target(Path("."), Path("out"), []),
            "nothing-by-this-id",
            [],
            remove_set=pytest.fail,
        )


# ---- the routes ---------------------------------------------------------------------


def opened(bare_workbench, tmp_path) -> str:
    folder = game(tmp_path / "forest")
    pid = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})[1]["id"]
    open_game(bare_workbench, pid)
    return str(folder)


def test_the_overview_sizes_each_set_and_counts_loose_caches_as_the_projects(
    bare_workbench, tmp_path
):
    folder_out = Path(opened(bare_workbench, tmp_path)) / "out"

    answer = get_json(bare_workbench.base, "/disk/overview.json")

    assert [r["id"] for r in answer["rules"]] == [r.id for r in prune.RULES]
    assert {r["id"]: r["default"] for r in answer["rules"]}["source-sets"] is False
    (project,) = answer["projects"]
    sets = {s["name"]: s for s in project["sets"]}
    assert sorted(sets) == ["raw", "raw-copy", "run", "walk"]
    assert sets["raw-copy"]["from"] == "raw"
    walk = sets["walk"]["kinds"]
    assert walk["frames"] and walk["versions"] and walk["cutouts"] and walk["sheets"]
    # What compose drew of the set is the set's, counted with its animations: it goes with it.
    assert walk["animations"] == (folder_out / "compose" / "walk-drawn" / "f0.png").stat().st_size
    assert sum(walk.values()) == sets["walk"]["bytes"]
    assert {r["rule"] for r in sets["walk"]["prunable"]} == {
        "compose-cache",
        "built-versions",
        "built-cutouts",
    }
    assert sets["run"]["prunable"] == []
    assert project["other"] > 0  # the drawing of the set that is gone
    assert project["bytes"] == sum(s["bytes"] for s in sets.values()) + project["other"]


def test_the_plan_lists_only_rules_that_found_something(bare_workbench, tmp_path):
    folder = opened(bare_workbench, tmp_path)

    plan = get_json(bare_workbench.base, "/disk/prune-plan")

    rows = {r["id"]: r for r in plan["rules"]}
    assert sorted(rows) == ["built-cutouts", "built-versions", "compose-cache", "source-sets"]
    assert rows["compose-cache"]["count"] == 2
    assert {(i["project"], i["key"]) for i in rows["built-versions"]["items"]} == {
        (str(Path(folder)), "walk")
    }


def test_a_prune_deletes_only_what_a_rule_finds_and_logs_one_event(bare_workbench, tmp_path):
    folder = opened(bare_workbench, tmp_path)
    out = Path(folder) / "out"

    status, answer = post_json(
        bare_workbench.base,
        "/disk/prune",
        {
            "items": [
                {"project": folder, "rule": "built-versions", "key": "walk"},
                {
                    "project": folder,
                    "rule": "built-versions",
                    "key": "run",
                },  # not built: no rule finds it
                {"project": folder, "rule": "compose-cache", "key": "gone"},
            ]
        },
    )

    assert status == 200
    assert sorted((p["rule"], p["key"]) for p in answer["pruned"]) == [
        ("built-versions", "walk"),
        ("compose-cache", "gone"),
    ]
    assert answer["freed"] == sum(p["bytes"] for p in answer["pruned"]) > 0
    assert not (out / "picked" / "walk").exists() and not (out / "compose" / "gone-drawn").exists()
    assert (out / "picked" / "run").is_dir() and (out / "cutouts" / "walk").is_dir()
    event = get_json(bare_workbench.base, "/events.json")["events"][0]
    assert event["kind"] == "pruned"
    assert set(event["rules"]) == {"built-versions", "compose-cache"}
    assert event["freed"] == answer["freed"]


def _link_in_its_own_catalog(folder: Path, name: str) -> None:
    """A character of the game in ``folder`` whose portrait is its set ``name``, kept in that
    game's own catalog file."""
    with for_project(folder).writing() as session:
        CatalogService(CatalogRepository(session)).save_character(
            {"name": "Fox", "portrait": {"kind": "frameset", "ref": name, "project": str(folder)}}
        )


def test_a_set_a_game_links_to_is_never_offered_with_no_game_open(bare_workbench, tmp_path):
    folder = game(tmp_path / "forest")
    _link_in_its_own_catalog(folder, "raw")
    post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})  # listed, not open

    plan = get_json(bare_workbench.base, "/disk/prune-plan")
    overview = get_json(bare_workbench.base, "/framesets/overview.json")

    assert "source-sets" not in {r["id"] for r in plan["rules"]}
    (project,) = overview["projects"]
    used = {s["name"]: s["used_by"] for s in project["sets"]}
    assert used["raw"] == ["character Fox (portrait)"] and used["walk"] == []


def test_a_prune_naming_an_unknown_rule_or_project_deletes_nothing(bare_workbench, tmp_path):
    folder = opened(bare_workbench, tmp_path)
    known = {"project": folder, "rule": "built-versions", "key": "walk"}
    plan = get_json(bare_workbench.base, "/disk/prune-plan")
    for wrong, code in (
        ({**known, "rule": "nope"}, "prune.rule_missing"),
        ({**known, "project": str(tmp_path / "nowhere")}, "project.unknown"),
    ):
        status, answer = post_json(bare_workbench.base, "/disk/prune", {"items": [known, wrong]})
        assert (status, answer["code"]) == (404, code)
        assert get_json(bare_workbench.base, "/disk/prune-plan") == plan


def test_a_prune_that_finds_nothing_logs_nothing(bare_workbench, tmp_path):
    folder = opened(bare_workbench, tmp_path)
    before = get_json(bare_workbench.base, "/events.json")["events"]

    status, answer = post_json(
        bare_workbench.base,
        "/disk/prune",
        {"items": [{"project": folder, "rule": "built-versions", "key": "run"}]},
    )

    assert status == 200 and answer == {"freed": 0, "pruned": []}
    assert get_json(bare_workbench.base, "/events.json")["events"] == before
