"""A workflow saved from ComfyUI either way comes in and renders, and every value it holds can be
set, whatever its model: ACE-Step 1.5 and YuE2 as their plain saves, neither known to the app."""

from __future__ import annotations

import json
import shutil

import pytest
from conftest import SAMPLES, TrackComfyClient, capture_comfy, get_json, post_json

from asset_workbench.features.make import pipeline_settings
from comfy_batch import load_workflow
from make.test_comfy_health import Down
from make.test_outside_tools import _made, _ok, _tool

ACE = SAMPLES / "workflows" / "audio_ace_step_1_5_text_to_song.json"
YUE = SAMPLES / "workflows" / "audio_yue2_text_to_song.json"
LYRICS = "[verse]\nMoss on the stairs"


def _imported(workbench, tmp_path, source, name="song.json"):
    copy = tmp_path / name
    shutil.copyfile(source, copy)
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(copy), "scope": "project"}
    )
    assert status == 200, data
    return data["imported"]


def _sent(clients):
    (graph,) = [graph for client in clients for graph in client.graphs]
    return {node_id: node["inputs"] for node_id, node in graph.items()}


@pytest.mark.parametrize("source", [ACE, YUE], ids=["ace", "yue"])
def test_a_plain_save_comes_in_as_the_graph_it_runs(workbench, tmp_path, source):
    entry = _imported(workbench, tmp_path, source)

    kept = json.loads((workbench.project / "pipelines" / "song.json").read_text(encoding="utf-8"))
    assert kept == load_workflow(source)
    assert (entry["type"], entry["needs"]) == ("audio", [])
    assert entry["title"].endswith("text to song")
    status, again = post_json(
        workbench.base,
        "/generate/import",
        {"path": str(tmp_path / "song.json"), "scope": "project"},
    )
    assert (status, again["code"]) == (409, "pipeline.exists")


def _older_save(tmp_path):
    """A plain save with no names on its values, as ComfyUI wrote them once."""
    old = tmp_path / "old.json"
    node = {"id": 3, "type": "Unheard", "widgets_values": [1], "inputs": [], "outputs": []}
    old.write_text(json.dumps({"nodes": [node], "links": []}), encoding="utf-8")
    return {"path": str(old), "scope": "project"}


def test_an_older_save_asks_for_comfyui_when_it_is_down(workbench, tmp_path):
    workbench.fakes.comfy = Down

    status, data = post_json(workbench.base, "/generate/import", _older_save(tmp_path))

    assert (status, data["code"]) == (400, "pipeline.needs_comfy")


def test_an_older_save_with_a_node_comfyui_does_not_know_is_refused(workbench, tmp_path):
    status, data = post_json(workbench.base, "/generate/import", _older_save(tmp_path))

    assert (status, data["code"]) == (400, "pipeline.not_api_format")


def test_every_other_value_is_listed_beside_the_sampler_s(workbench, tmp_path):
    _imported(workbench, tmp_path, YUE)

    answer = get_json(workbench.base, "/generate/params?workflow=project:song.json")

    assert {f["widget"] for f in answer["fields"]} >= {"steps", "cfg"}
    author = [p["label"] for p in answer["more"] if p["group"] == "author"]
    assert author == ["mode", "ABC_planning", "max_duration", "ckpt_name"]
    assert "repetition_penalty" in {p["label"] for p in answer["more"]}


def test_an_agent_reads_a_pipeline_s_settings_and_renders_with_them(workbench, tmp_path):
    _imported(workbench, tmp_path, ACE)
    clients = capture_comfy(workbench, TrackComfyClient)

    listed = _ok(workbench, "list_pipelines", {"pipeline": "song"})["result"]
    names = {s["label"]: s["setting"] for s in listed["settings"]}
    assert listed["settings_of"] == "project:song.json"
    settings = {names["bpm"]: 90, names["keyscale"]: "C major", names["Song Duration"]: 45}
    asked = {"prompt": "doom", "pipeline": "song", "lyrics": LYRICS, "seed": 7}
    _made(
        workbench, _ok(workbench, "generate", {**asked, "settings": settings})["result"]["job_id"]
    )

    sent = _sent(clients)
    encoder = sent["94"]
    assert (encoder["tags"], encoder["lyrics"]) == ("doom", LYRICS)
    assert (encoder["bpm"], encoder["keyscale"]) == (90, "C major")
    assert encoder["duration"] == sent["98"]["seconds"] == 45
    assert encoder["seed"] == sent["3"]["seed"] == 7


def test_yue2_s_words_go_to_its_text_nodes(workbench, tmp_path):
    _imported(workbench, tmp_path, YUE)
    clients = capture_comfy(workbench, TrackComfyClient)
    asked = {"prompt": "sea shanty", "pipeline": "song", "lyrics": LYRICS, "seed": 7}
    settings = {"33:24.mode": "melody", "33:31.value": False}

    _made(
        workbench, _ok(workbench, "generate", {**asked, "settings": settings})["result"]["job_id"]
    )

    sent = _sent(clients)
    assert (sent["33:36"]["value"], sent["33:37"]["value"]) == ("sea shanty", LYRICS)
    assert sent["33:24"]["mode"] == sent["33:25"]["mode"] == "melody"
    assert sent["33:31"]["value"] is False and sent["33:34"]["seed"] == 7


@pytest.mark.parametrize(
    ("settings", "code"),
    [
        ({"94.tempo": 90}, "render.setting_unknown"),
        ({"94.lyrics": "la"}, "render.setting_unknown"),  # generate's own argument
        ({"94.bpm": "fast"}, "render.setting_unfit"),
        ({"94.generate_audio_codes": 1}, "render.setting_unfit"),
    ],
)
def test_a_setting_that_does_not_fit_is_refused_before_it_is_in_line(
    workbench, tmp_path, settings, code
):
    _imported(workbench, tmp_path, ACE)
    asked = {"prompt": "doom", "pipeline": "song", "settings": settings}

    status, answer = _tool(workbench, "generate", asked)

    assert (status, answer["code"]) == (400, code)
    assert get_json(workbench.base, "/renders")["entries"] == []


def test_a_range_and_a_choice_are_held_to_when_comfyui_says_them():
    graph = load_workflow(ACE)
    spec = {
        "bpm": ["INT", {"min": 10, "max": 300}],
        "keyscale": ["COMBO", {"options": ["C major", "E minor"]}],
    }
    info = {"TextEncodeAceStepAudio1.5": {"input": {"required": spec}}}
    for name, value in (("94.bpm", 301), ("94.bpm", 90.5), ("94.keyscale", "H major")):
        with pytest.raises(ValueError, match=name):
            pipeline_settings.overrides(graph, info, {name: value}, "song.json")
    fits = {"94.bpm": 300, "94.keyscale": "C major"}
    assert pipeline_settings.overrides(graph, info, fits, "song.json") == {
        "94": {"bpm": 300, "keyscale": "C major"}
    }
