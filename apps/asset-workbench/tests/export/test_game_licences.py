"""game › licences: the sheets the game export put in the game's folder, each traced up its frame
set's history to the pipelines its renders were made with, and what their models' licences let
a studio in the EU or elsewhere do (features/catalog/exports/licences.py); and the sounds, each
traced to the voice server's model or the pipeline its track was rendered with."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from conftest import get_json, post_json
from stand_in_voice import speaking

from asset_workbench import lineage
from asset_workbench.features.catalog.catalog_service import SoundsRead
from asset_workbench.features.catalog.exports.licences import EFFECTS, SPEECH, Check
from export.test_game_export import _game, _linked_enemy
from export.test_sound_export import _used_door
from sprite_workbench.web.errors import Invalid

QWEN_2_1 = "starter:image_qwen_image_2_1_edit.json"
H3 = "starter:video_minimax_h3_image_to_video.json"


def _made_with(folder, set_name: str, render: str, workflow: str, media: str = "image") -> None:
    """Record ``set_name`` as built from render ``render``, made with ``workflow``."""
    child = lineage.node(lineage.ref("frameset", folder, set_name), label=set_name)
    parent = lineage.node(
        lineage.ref("render", folder, render), label=render, workflow=workflow, media=media
    )
    lineage.default(folder).record(child, [{**parent, "role": "frames of"}], op="build")


def _exported(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)
    body = {"engine": "godot", "folder": str(game), "hold_drift": False}
    status, done = post_json(workbench.base, "/catalog/export/game", body)
    assert status == 200 and len(done["written"]) == 2, done
    return body


def _files(answer):
    return {f["id"]: f for f in answer["files"]}


def test_a_sheet_from_a_research_only_model_needs_a_look_and_one_from_h3_is_not_in_the_eu(
    workbench, tmp_path
):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "idle-set", "r1", QWEN_2_1)
    _made_with(workbench.project, "attack-set", "c1", H3, media="video")

    status, answer = post_json(workbench.base, "/catalog/export/game/licences", body)

    assert status == 200, answer
    assert answer["region"] == "eu" and answer["read"] == "2026-11-21"
    files = _files(answer)
    idle, attack = files["moss_imp/idle"], files["moss_imp/attack"]
    assert idle["path"] == "moss_imp/idle.png" and idle["set"] == "idle-set"
    assert idle["verdict"] == "not_commercial" and idle["renders"] == 1
    assert [p["name"] for p in idle["pipelines"]] == ["image_qwen_image_2_1_edit"]
    assert attack["verdict"] == "not_here" and attack["media"] == ["video"]
    assert answer["counts"] == {"look": 2, "condition": 0, "ok": 0, "none": 0}
    assert "Qwen-Image 2.1" in answer["models"] and "MiniMax H3" in answer["models"]
    assert answer["media"] == ["image", "video"]


def test_the_models_view_has_a_row_per_model_with_its_pipelines_files_and_links(
    workbench, tmp_path
):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "idle-set", "r1", QWEN_2_1)
    _made_with(workbench.project, "attack-set", "c1", H3, media="video")

    _, answer = post_json(workbench.base, "/catalog/export/game/licences", body)

    uses = answer["uses"]
    assert [u["name"] for u in uses] == ["MiniMax H3", "Qwen-Image 2.1", "Qwen3-VL"]
    h3, qwen, vl = uses
    assert h3["verdict"] == "not_here" and h3["files"] == 1
    assert h3["pipelines"] == ["video_minimax_h3_image_to_video"]
    assert qwen["verdict"] == "not_commercial" and qwen["licence"] == "Qwen research licence"
    assert vl["verdict"] == "ok" and vl["pipelines"] == ["image_qwen_image_2_1_edit"]
    assert all(u["page"].startswith("https://") and u["url"].startswith("https://") for u in uses)


def test_outside_the_eu_h3_has_its_condition_and_the_check_follows_the_setting(workbench, tmp_path):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "attack-set", "c1", H3, media="video")
    status, _ = post_json(workbench.base, "/settings", {"studio_region": "elsewhere"})
    assert status == 200

    _, answer = post_json(workbench.base, "/catalog/export/game/licences", body)

    files = _files(answer)
    assert answer["region"] == "elsewhere"
    assert files["moss_imp/attack"]["verdict"] == "condition"
    # idle has no render in its history: no model made it, and it comes last.
    assert files["moss_imp/idle"]["verdict"] == "none"
    assert [f["id"] for f in answer["files"]] == ["moss_imp/attack", "moss_imp/idle"]
    assert answer["counts"] == {"look": 0, "condition": 1, "ok": 0, "none": 1}


def test_a_pipeline_that_is_gone_is_not_known(workbench, tmp_path):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "idle-set", "r1", "project:gone.json")

    _, answer = post_json(workbench.base, "/catalog/export/game/licences", body)

    (pipeline,) = _files(answer)["moss_imp/idle"]["pipelines"]
    assert pipeline == {
        "ref": "project:gone.json",
        "name": "gone",
        "verdict": "unknown",
        "models": [],
        "gone": True,
    }


def _own_pipeline(folder, name: str, model: str) -> None:
    """A project pipeline in ``folder`` whose one loader names ``model``."""
    pipelines = folder / "pipelines"
    pipelines.mkdir(parents=True, exist_ok=True)
    graph = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": model}}}
    (pipelines / name).write_text(json.dumps(graph), encoding="utf-8")


def test_a_project_pipeline_is_read_from_the_project_its_render_is_in(workbench, tmp_path):
    body = _exported(workbench, tmp_path)
    other = tmp_path / "other-project"
    # The same name in two projects: the render's own is the one read, not the open game's.
    _own_pipeline(other, "own.json", "qwen_image_2.1_int8.safetensors")
    _own_pipeline(workbench.project, "own.json", "unheard_of_model.safetensors")
    # The render's game is found by its id among the games the workbench knows.
    post_json(workbench.base, "/projects/add", {"path": str(other)})
    child = lineage.node(lineage.ref("frameset", workbench.project, "idle-set"), label="idle-set")
    parent = lineage.node(lineage.ref("render", other, "r9"), workflow="project:own.json")
    lineage.default(workbench.project).record(child, [{**parent, "role": "frames of"}], op="build")
    _made_with(workbench.project, "attack-set", "c1", "project:own.json")

    _, answer = post_json(workbench.base, "/catalog/export/game/licences", body)

    files = _files(answer)
    (idle,) = files["moss_imp/idle"]["pipelines"]
    assert idle["verdict"] == "not_commercial" and "gone" not in idle
    (attack,) = files["moss_imp/attack"]["pipelines"]
    assert attack["verdict"] == "unknown" and "gone" not in attack


def test_a_sheet_the_export_never_wrote_is_not_listed(workbench, tmp_path):
    _linked_enemy(workbench, tmp_path)
    game = _game(tmp_path)

    _, answer = post_json(workbench.base, "/catalog/export/game/licences", {"folder": str(game)})

    assert answer["files"] == []


def test_without_the_games_folder_it_is_refused(workbench):
    status, answer = post_json(workbench.base, "/catalog/export/game/licences", {"folder": ""})

    assert status == 400 and answer["code"] == "export.no_folder"


def test_a_studio_region_outside_the_list_is_refused(workbench):
    status, answer = post_json(workbench.base, "/settings", {"studio_region": "mars"})

    assert status == 400 and answer["code"] == "settings.studio_region_unknown"


def test_settings_models_lists_every_known_model_read_for_the_studios_region(workbench):
    answer = get_json(workbench.base, "/settings/models")

    assert answer["region"] == "eu" and answer["read"] == "2026-11-21"
    rows = {r["name"]: r for r in answer["models"]}
    assert answer["models"][0]["support"] == "starter"
    assert rows["MiniMax H3"]["verdict"] == "not_here"
    assert rows["MiniMax H3"]["starters"] == ["video_minimax_h3_image_to_video.json"]
    assert rows["Krea 2"]["verdict"] == "condition" and rows["Krea 2"]["support"] == "works"
    post_json(workbench.base, "/settings", {"studio_region": "elsewhere"})
    again = {r["name"]: r for r in get_json(workbench.base, "/settings/models")["models"]}
    assert again["MiniMax H3"]["verdict"] == "condition"


# ---- sounds and lines -------------------------------------------------------------


def test_a_sound_in_the_games_folder_is_the_voice_servers_model_whatever_the_body_asks(
    workbench, monkeypatch, tmp_path
):
    speaking(monkeypatch)
    _used_door(workbench)
    body = {"engine": "godot", "folder": str(_game(tmp_path))}
    asked = "/catalog/export/game/licences"
    assert post_json(workbench.base, asked, {**body, "sounds": True})[1]["files"] == []
    post_json(workbench.base, "/catalog/export/game", {**body, "sounds": True})

    _, answer = post_json(workbench.base, asked, body)

    (door,) = answer["files"]
    assert (door["path"], door["kind"], door["set"]) == (
        "sounds/game/door_creak_1.wav",
        "sound",
        "",
    )
    assert len(door["tracks"]) == 1
    assert (door["verdict"], door["pipelines"][0]["name"]) == ("ok", "smidja-voice")
    assert answer["models"] == ["MOSS-SoundEffect"] and answer["media"] == ["audio"]


def _heard(tmp_path, *tracks: str, spoken=(), made=(), **entries) -> dict:
    """What the check says of a sound that plays ``tracks``: ``entries`` are the assets' own."""

    def resolve(ref: str, folder: Path) -> Path:
        path = folder / "pipelines" / ref.partition(":")[2]
        if not path.is_file():
            raise Invalid("pipeline.missing", "no such pipeline")
        return path

    row = {"id": "sounds/game/creak", "takes": [{"track": t, "path": t} for t in tracks]}
    heard = SoundsRead([], [{"library_id": track} for track in made], [], spoken)
    run = Check(SimpleNamespace(resolve_workflow=resolve), "eu")
    return run.sound("creak_1.wav", row, heard, entries.get, tmp_path)


def test_a_line_is_the_servers_speech_and_a_sound_of_both_kinds_names_both(tmp_path):
    line = _heard(tmp_path, "a", "b", spoken=("a", "b"))
    ((pipeline,), models) = line["pipelines"], line["pipelines"][0]["models"]
    assert (pipeline["ref"], models[0]["model"]) == ("smidja-voice:voices", SPEECH)
    both = _heard(tmp_path, "a", "b", spoken=("a",), made=("b",))
    assert [each["models"][0]["model"] for each in both["pipelines"]] == [SPEECH, EFFECTS]


def test_a_track_rendered_here_is_its_pipelines_and_one_handed_in_is_no_models(tmp_path):
    _own_pipeline(tmp_path, "sfx.json", "mmaudio_large_44k_v2.safetensors")
    by_entry = {"id": "a", "params": {"workflow": "project:sfx.json"}}
    file = _heard(tmp_path, "a", a=by_entry)
    assert (file["verdict"], file["renders"]) == ("not_commercial", 1)
    assert [each["name"] for each in file["pipelines"]] == ["sfx"]

    # The history says it before the entry does.
    child = lineage.node(lineage.ref("library", None, "b"))
    render = lineage.node(lineage.ref("render", tmp_path, "r1"), workflow="project:gone.json")
    lineage.default(tmp_path).record(child, [{**render, "role": "kept from"}], op="keep")
    file = _heard(tmp_path, "b", b={"id": "b", "params": {"workflow": "project:sfx.json"}})
    assert (file["verdict"], file["pipelines"][0]["name"]) == ("unknown", "gone")

    handed_in = _heard(tmp_path, "c", c={"id": "c", "imported": True})
    assert (handed_in["verdict"], handed_in["pipelines"]) == ("none", [])
