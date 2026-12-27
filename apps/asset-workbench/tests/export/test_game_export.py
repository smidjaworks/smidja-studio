"""The game export: a sheet per finished animation, packed into the game's folder, and what was
changed there since kept unless asked (the folder is a workbench_export.GameFolder)."""

from __future__ import annotations

import json

from catalog.test_catalog_routes import _built_slot, _walker_set, enemy
from conftest import post_json, save_animation


def _linked_enemy(wb, tmp_path, statuses=("approved", "approved"), *, attack_loops=True):
    """Moss Imp, 40 px tall: idle links an even set, attack a set with one frame 50% taller; both
    approved unless `statuses` (idle's, attack's) say otherwise. Attack is a type that loops here,
    so it is held to the height, unless `attack_loops` is off (as a new catalog has it)."""
    _walker_set(wb, tmp_path, [40, 40, 40], name="idle-set")
    _walker_set(wb, tmp_path, [40, 60, 40], name="attack-set")
    template, character, t = enemy(wb, directions=1)
    post_json(wb.base, "/catalog/characters/save", {"id": character, "standing_height": 40})
    if attack_loops:
        post_json(wb.base, "/catalog/anim-types/save", {"id": t["attack"], "loops": True})
    for (anim, ref), status in zip(
        (("idle", "idle-set"), ("attack", "attack-set")), statuses, strict=True
    ):
        post_json(
            wb.base,
            "/catalog/animations/save",
            {
                "character_id": character,
                "anim_type_id": t[anim],
                "status": status,
                "source": {"kind": "frameset", "ref": ref, "project": str(wb.project)},
            },
        )
    return character


def _game(tmp_path):
    game = tmp_path / "game-art"
    game.mkdir()
    return game


def _rows(plan):
    return {r["id"]: r for r in plan["rows"]}


def test_the_export_plan_lists_a_sheet_per_approved_animation_and_holds_back_the_one_that_drifts(
    workbench, tmp_path
):
    _linked_enemy(workbench, tmp_path)

    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {"engine": "godot"})

    rows = _rows(plan)
    assert list(rows) == ["moss_imp/attack", "moss_imp/idle"]
    assert rows["moss_imp/idle"]["on"] and rows["moss_imp/idle"]["state"] == "approved"
    assert rows["moss_imp/idle"]["files"] == [".png", ".json", ".tres"]
    assert rows["moss_imp/idle"]["size"] == "3 × 64 px"
    held = rows["moss_imp/attack"]
    assert (
        not held["on"]
        and held["exportable"]
        and held["state"] == "height off 50%"
        and held["tone"] == "warn"
    )
    # What the page words them from: a key for the state and the note, and their values.
    assert rows["moss_imp/idle"]["said"] == {"state": "approved", "params": {}}
    assert held["said"]["state"] == "height_off" and held["said"]["note"] == "drift"
    assert held["said"]["params"]["percent"] == 50
    # The manifest previews what is ticked.
    assert list(json.loads(plan["manifest"])["moss_imp"]) == ["idle"]
    _, loose = post_json(workbench.base, "/catalog/export/game/plan", {"hold_drift": False})
    assert all(r["on"] for r in loose["rows"])


def test_a_type_that_plays_once_is_not_held_back_nor_noted_for_its_height(workbench, tmp_path):
    # As the line-up and the reel: an attack or a death is meant to stand taller or shorter.
    _linked_enemy(workbench, tmp_path, attack_loops=False)

    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {"engine": "godot"})

    attack = _rows(plan)["moss_imp/attack"]
    assert attack["on"] and attack["state"] == "approved" and attack["tone"] == "ok"
    assert "note" not in attack and attack["said"] == {"state": "approved", "params": {}}
    assert attack["drift"] == 50
    assert list(json.loads(plan["manifest"])["moss_imp"]) == ["attack", "idle"]


def test_the_export_plan_counts_the_sheets_each_which_would_list(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path, statuses=("approved", "needs_review"))

    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {"which": "approved"})

    assert list(_rows(plan)) == ["moss_imp/idle"]
    # The count on each of the dialog's "which sheets" choices, whichever is chosen.
    assert plan["which_counts"] == {"approved": 1, "review": 2, "all": 2}


def test_an_export_writes_each_ticked_sheet_with_its_atlas_and_engine_file_and_keeps_assets_json(
    workbench, tmp_path
):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)

    _, plan = post_json(
        workbench.base, "/catalog/export/game/plan", {"engine": "godot", "folder": str(game)}
    )
    assert [f["state"] for f in _rows(plan)["moss_imp/idle"]["paths"]] == ["new", "new", "new"]
    assert plan["counts"]["new"] == 3

    status, done = post_json(
        workbench.base, "/catalog/export/game", {"engine": "godot", "folder": str(game)}
    )

    assert status == 200, done
    assert done["written"] == [
        {
            "id": "moss_imp/idle",
            "files": ["moss_imp/idle.json", "moss_imp/idle.png", "moss_imp/idle.tres"],
        }
    ]
    assert sorted(p.name for p in (game / "moss_imp").iterdir()) == [
        "idle.json",
        "idle.png",
        "idle.tres",
    ]
    atlas = json.loads((game / "moss_imp" / "idle.json").read_text(encoding="utf-8"))
    assert atlas["frames"][0]["data"]["pivot"] == [
        32,
        64,
    ]  # no anchors set: the bottom centre of the frame
    assert atlas["sheet"]["file"] == "idle.png"
    assert "source" not in atlas  # the frames' folder on this computer stays here
    tres = (game / "moss_imp" / "idle.tres").read_text(encoding="utf-8")
    assert '"name": &"idle"' in tres and 'path="idle.png"' in tres
    manifest = json.loads((game / "assets.json").read_text(encoding="utf-8"))
    assert manifest["moss_imp"]["idle"]["default"] == {
        "sheet": "moss_imp/idle.png",
        "frames": 3,
        "fps": 8,
        "loop": True,
        "cell": [64, 64],
        "pivot": [32, 64],
    }
    ledger = json.loads((game / ".workbench.json").read_text(encoding="utf-8"))["files"]
    # assets.json goes through the folder too, so its ledger knows it like the sheets.
    assert set(ledger) == {
        "assets.json",
        "moss_imp/idle.json",
        "moss_imp/idle.png",
        "moss_imp/idle.tres",
    }


def test_a_second_export_writes_nothing_that_is_the_same(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)
    post_json(workbench.base, "/catalog/export/game", {"folder": str(game)})
    png = game / "moss_imp" / "idle.png"
    before = png.stat().st_mtime_ns

    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {"folder": str(game)})
    assert (
        _rows(plan)["moss_imp/idle"]["write"] == "update"
        and _rows(plan)["moss_imp/idle"]["state"] == "approved"
    )
    _, again = post_json(workbench.base, "/catalog/export/game", {"folder": str(game)})

    assert again["written"] == [] and again["skipped"] == [
        {"id": "moss_imp/idle", "why": "unchanged"}
    ]
    assert again["counts"]["unchanged"] == 3 and png.stat().st_mtime_ns == before


def test_a_sheet_changed_in_the_game_stops_the_export_unless_kept_or_replaced(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)
    post_json(workbench.base, "/catalog/export/game", {"folder": str(game)})
    tres = game / "moss_imp" / "idle.tres"
    tres.write_text(tres.read_text(encoding="utf-8") + "\n; tuned in Godot\n", encoding="utf-8")

    _, plan = post_json(
        workbench.base, "/catalog/export/game/plan", {"folder": str(game), "hold_drift": False}
    )
    idle = _rows(plan)["moss_imp/idle"]
    assert (
        idle["state"] == "changed in game"
        and idle["tone"] == "warn"
        and idle["on"]
        and plan["counts"]["changed"] == 1
    )
    assert idle["said"]["state"] == idle["said"]["note"] == "changed_in_game"
    body = {"folder": str(game), "hold_drift": False}

    _, asked = post_json(workbench.base, "/catalog/export/game", body)
    assert (
        asked["stopped"] is True
        and asked["written"] == []
        and not (game / "moss_imp" / "attack.png").exists()
    )
    _, kept = post_json(workbench.base, "/catalog/export/game", {**body, "conflicts": "keep"})
    assert [w["id"] for w in kept["written"]] == ["moss_imp/attack"]
    assert {"id": "moss_imp/idle", "why": "kept the game's copy"} in kept["skipped"]
    assert "tuned in Godot" in tres.read_text(encoding="utf-8")
    _, replaced = post_json(
        workbench.base, "/catalog/export/game", {**body, "conflicts": "replace"}
    )
    assert replaced["written"] == [{"id": "moss_imp/idle", "files": ["moss_imp/idle.tres"]}]
    assert "tuned in Godot" not in tres.read_text(encoding="utf-8")


def test_a_sheet_the_workbench_never_wrote_is_not_written_over_and_replace_from_before_still_works(
    workbench, tmp_path
):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)
    (game / "moss_imp").mkdir()
    (game / "moss_imp" / "idle.png").write_bytes(b"drawn by hand")

    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {"folder": str(game)})
    idle = _rows(plan)["moss_imp/idle"]
    assert idle["state"] == "not written here" and [f["recorded"] for f in idle["paths"]] == [
        False,
        False,
        False,
    ]
    _, asked = post_json(workbench.base, "/catalog/export/game", {"folder": str(game)})
    assert (
        asked["stopped"] is True
        and (game / "moss_imp" / "idle.png").read_bytes() == b"drawn by hand"
    )
    # A body from before conflicts: replace true writes over it.
    _, forced = post_json(
        workbench.base, "/catalog/export/game", {"folder": str(game), "replace": True}
    )
    assert (
        forced["stopped"] is False
        and (game / "moss_imp" / "idle.png").read_bytes() != b"drawn by hand"
    )


def test_an_export_refuses_a_bad_folder_pattern_engine_or_choice(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    for body, code in (
        ({"folder": ""}, "export.no_folder"),
        ({"folder": str(tmp_path / "nope")}, "export.folder_missing"),
        ({"folder": str(tmp_path), "pattern": "sheets"}, "export.pattern_no_token"),
        ({"folder": str(tmp_path), "pattern": "{hero}/x"}, "export.pattern_token_unknown"),
        ({"folder": str(tmp_path), "engine": "cocos"}, "export.engine_unknown"),
        ({"folder": str(tmp_path), "conflicts": "maybe"}, "export.conflicts_unknown"),
        ({"folder": str(tmp_path), "which": "nope"}, "export.which_unknown"),
        ({"folder": str(tmp_path), "variations": "nope"}, "export.variations_unknown"),
    ):
        status, answer = post_json(workbench.base, "/catalog/export/game", body)
        assert (status, answer["code"]) == (400, code), (body, answer)


def test_a_folder_of_only_spaces_is_no_folder_and_one_typed_with_spaces_round_it_is_found(
    workbench, tmp_path
):
    _linked_enemy(workbench, tmp_path)
    status, answer = post_json(workbench.base, "/catalog/export/game", {"folder": "   "})
    assert status == 400 and answer["code"] == "export.no_folder", answer
    game = _game(tmp_path)
    status, done = post_json(workbench.base, "/catalog/export/game", {"folder": f"  {game} "})
    assert status == 200 and done["written"], done


def test_an_id_pattern_cannot_climb_out_of_the_game_folder(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = tmp_path / "art"
    game.mkdir()
    _, done = post_json(
        workbench.base,
        "/catalog/export/game",
        {"folder": str(game), "pattern": "../../{character}/{animation}"},
    )
    assert [w["id"] for w in done["written"]] == ["moss_imp/idle"]
    assert (game / "moss_imp" / "idle.png").is_file() and not (tmp_path / "moss_imp").exists()


def test_an_export_plays_the_slot_s_sheet_animation_at_its_own_timing(workbench, tmp_path):
    slot_id = _built_slot(workbench)
    post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    save_animation(workbench.base, fps=4)
    post_json(
        workbench.base, "/catalog/animations/save", {"id": slot_id, "status": "approved", "fps": 12}
    )
    game = _game(tmp_path)

    _, plan = post_json(workbench.base, "/catalog/export/game/plan", {"engine": "godot"})
    row = next(r for r in plan["rows"] if r["animation_id"] == slot_id)
    assert row["fps"] == 4 and row["sheet_animation"]["name"] == "anim"

    status, done = post_json(
        workbench.base,
        "/catalog/export/game",
        {"engine": "godot", "folder": str(game), "hold_drift": False},
    )
    assert status == 200, done
    written = game / f"{row['id']}.json"
    atlas = json.loads(written.read_text(encoding="utf-8"))
    assert [(a["name"], a["durations"]) for a in atlas["animations"]] == [
        (row["id"].rsplit("/", 1)[-1], [250, 250, 250])
    ]
    entry = json.loads((game / "assets.json").read_text(encoding="utf-8"))["moss_imp"]["idle"][
        "default"
    ]
    assert entry["animation"] == "anim" and entry["fps"] == 4


def test_an_animation_of_a_set_that_joined_the_sheet_is_packed_from_that_set():
    # Canvas C2: a sheet carries other sets after its own frames, and says where each set's are.
    from asset_workbench.features.catalog.exports.game import _sheet_animation

    atlas = {
        "frames": [{"file": f"frame_{i % 3}.png"} for i in range(5)],
        "sets": [
            {"set": "fox", "first": 0, "count": 3, "folder": "/sets/fox"},
            {"set": "fox-run", "first": 3, "count": 2, "folder": "/cutouts/fox-run"},
        ],
        "animations": [
            {"name": "idle", "frames": [0, 1], "durations": [100, 100], "loop": 0},
            {"name": "run", "frames": [3, 4, 3], "durations": [80, 80, 80], "loop": 0},
            {"name": "both", "frames": [2, 3], "durations": [80, 80], "loop": 0},
            # Canvas C6: a flip plays mirrored copies the export has no file for.
            {"name": "idle_left", "flip_of": "idle", "flip": "h", "frames": [4], "durations": [80]},
        ],
    }
    slot = {"sheet_ref": "s", "anim_name": ""}

    def named(name):
        return _sheet_animation({**slot, "anim_name": name}, lambda ref: atlas)

    assert "folder" not in named("idle")
    assert named("run")["folder"] == "/cutouts/fox-run"
    assert named("run")["stems"] == ["frame_0", "frame_1", "frame_0"]
    assert named("both") == {"name": "both", "mixed": True}
    assert named("idle_left") == {"name": "idle_left", "flip_of": "idle"}


def test_an_animation_of_the_open_set_packed_after_the_others_needs_no_folder():
    # Packed with own_at, the open set's frames follow a joined set's; its span is marked own.
    from asset_workbench.features.catalog.exports.game import _sheet_animation

    atlas = {
        "frames": [{"file": f"frame_{i % 3}.png"} for i in range(5)],
        "sets": [
            {"set": "fox-run", "first": 0, "count": 2, "folder": "/cutouts/fox-run", "own": False},
            {"set": "fox", "first": 2, "count": 3, "folder": "/sets/fox", "own": True},
        ],
        "animations": [
            {"name": "idle", "frames": [2, 3], "durations": [100, 100], "loop": 0},
            {"name": "run", "frames": [0, 1], "durations": [80, 80], "loop": 0},
        ],
    }

    def named(name):
        return _sheet_animation({"sheet_ref": "s", "anim_name": name}, lambda ref: atlas)

    assert "folder" not in named("idle")
    assert named("run")["folder"] == "/cutouts/fox-run"


def test_an_animation_kept_in_parts_is_played_once_through():
    # Sheet grid + section loops canvas, L3: a loop until the game says is three animations.
    from asset_workbench.features.catalog.exports.game import _sheet_animation

    atlas = {
        "frames": [{"file": f"frame_{i}.png"} for i in range(4)],
        "animations": [
            {
                "name": "jump_start",
                "part_of": "jump",
                "part": "start",
                "frames": [0],
                "durations": [100],
                "loop": 1,
            },
            {
                "name": "jump_loop",
                "part_of": "jump",
                "part": "loop",
                "frames": [1, 2],
                "durations": [80, 80],
                "loop": 0,
            },
            {
                "name": "jump_end",
                "part_of": "jump",
                "part": "end",
                "frames": [3],
                "durations": [120],
                "loop": 1,
            },
        ],
    }
    found = _sheet_animation({"sheet_ref": "s", "anim_name": "jump"}, lambda ref: atlas)

    assert found["stems"] == ["frame_0", "frame_1", "frame_2", "frame_3"]
    assert found["durations"] == [100, 80, 80, 120]
    assert _sheet_animation({"sheet_ref": "s", "anim_name": "hop"}, lambda ref: atlas) is None


def test_an_agent_is_told_the_plan_and_writes_only_when_it_says_so(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)

    status, planned = post_json(
        workbench.base, "/agent/tools/export_game", {"folder": str(game), "engine": "godot"}
    )
    assert status == 200, planned
    assert not planned["result"]["wrote"]
    assert "1 of 2 sheets" in planned["text"]
    assert "height off 50%" in planned["text"]
    # `only` takes the plan's ids, so the words name them too.
    assert all(row["animation_id"] in planned["text"] for row in planned["result"]["sheets"])
    assert list(game.iterdir()) == []

    status, done = post_json(
        workbench.base,
        "/agent/tools/export_game",
        {"folder": str(game), "engine": "godot", "write": True},
    )
    assert status == 200, done
    assert [row["id"] for row in done["result"]["written"]] == ["moss_imp/idle"]
    assert (game / "moss_imp" / "idle.tres").is_file()
    # The sheets are the plan's, named, after a write too.
    assert done["result"]["sheets"] == planned["result"]["sheets"]


def test_an_agents_plan_ticks_the_sheets_its_write_then_writes(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)
    tool, asked = "/agent/tools/export_game", {"folder": str(game)}
    _, plan = post_json(workbench.base, tool, asked)
    ids = {row["id"]: row["animation_id"] for row in plan["result"]["sheets"]}
    # The attack is held back by the plan itself, for its height.
    asked["only"] = [ids["moss_imp/attack"]]

    _, planned = post_json(workbench.base, tool, asked)

    ticked = [row["id"] for row in planned["result"]["sheets"] if row["on"]]
    assert ticked == ["moss_imp/attack"]
    assert "1 of 2 sheets" in planned["text"]
    _, done = post_json(workbench.base, tool, {**asked, "write": True})
    assert [row["id"] for row in done["result"]["written"]] == ticked


def test_an_export_of_a_sheet_the_plan_has_not_writes_nothing(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)
    asked = {
        "folder": str(game),
        "only": ["moss_imp/idle"],
        "write": True,
    }  # an id, no animation_id

    status, said = post_json(workbench.base, "/agent/tools/export_game", asked)

    assert (status, said["code"]) == (400, "agent.bad_args"), said
    assert "moss_imp/idle" in said["message"]
    assert list(game.iterdir()) == []


def test_an_agent_is_told_which_file_stopped_its_export(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    asked = {"folder": str(_game(tmp_path)), "write": True}
    post_json(workbench.base, "/agent/tools/export_game", asked)
    tres = tmp_path / "game-art" / "moss_imp" / "idle.tres"
    tres.write_text("tuned in Godot", encoding="utf-8")

    _, stopped = post_json(workbench.base, "/agent/tools/export_game", asked)

    result = stopped["result"]
    assert result["wrote"] is False and result["refused"] == ["moss_imp/idle.tres"]
    assert "moss_imp/idle.tres" in stopped["text"] and "keep or replace" in result["why"]
    assert {row["id"] for row in result["sheets"]} == {"moss_imp/idle", "moss_imp/attack"}
    assert tres.read_text(encoding="utf-8") == "tuned in Godot"


def test_an_agent_is_told_of_the_sheets_nobody_approved_yet(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path, statuses=("needs_review", "needs_review"))
    asked = {"folder": str(_game(tmp_path))}

    _, planned = post_json(workbench.base, "/agent/tools/export_game", asked)

    assert planned["result"] == {"wrote": False, "sheets": [], "left_out": 2}
    assert "2 more left out by status" in planned["text"]
    _, wider = post_json(workbench.base, "/agent/tools/export_game", {**asked, "which": "review"})
    assert (len(wider["result"]["sheets"]), wider["result"]["left_out"]) == (2, 0)
    assert "left out" not in wider["text"]
