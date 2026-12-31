"""A workflow saved from ComfyUI either way comes in and renders, and every value it holds can be
set, whatever its model: ACE-Step 1.5 and YuE2 as their plain saves."""

from __future__ import annotations

import json
import shutil

import pytest
from conftest import SAMPLES, FakeComfyClient, TrackComfyClient, capture_comfy, get_json, post_json

from asset_workbench.features.make import pipeline_settings
from asset_workbench.services.comfy_service import STARTER_DIR
from asset_workbench.services.media_knobs import track_knobs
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

    assert (status, data["code"]) == (400, "pipeline.nodes_unknown")
    assert data["params"] == {"nodes": "Unheard"}


def test_an_older_save_whose_values_are_not_certain_is_refused_by_its_node(workbench, tmp_path):
    class Knows(FakeComfyClient):
        def object_info(self):
            return {"Unheard": {"input": {"required": {"mode": ["BOOLEAN", {}]}}}}

    workbench.fakes.comfy = Knows

    status, data = post_json(workbench.base, "/generate/import", _older_save(tmp_path))

    assert (status, data["code"]) == (400, "pipeline.node_unreadable")
    assert data["params"] == {"node": "Unheard"}


def test_an_older_save_put_in_the_folder_by_hand_says_to_import_it(workbench, tmp_path):
    folder = workbench.project / "pipelines"
    folder.mkdir()
    shutil.copyfile(_older_save(tmp_path)["path"], folder / "song.json")

    status, data = _params(workbench)

    assert (status, data["code"]) == (400, "pipeline.unread")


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


def _params(workbench):
    path = "/generate/params?workflow=project:song.json"
    return post_json(workbench.base, path, None, method="GET")


def _odd(tmp_path, change):
    """ACE-Step's workflow with something in it the app does not find by itself."""
    graph = load_workflow(ACE)
    change(graph)
    source = tmp_path / "odd.json"
    source.write_text(json.dumps(graph), encoding="utf-8")
    return source


def _rename_the_prompt_s_input(graph):
    graph["94"]["inputs"]["mood"] = graph["94"]["inputs"].pop("tags")


def _take_an_unknown_sampler(graph):
    graph["3"]["class_type"] = "KSampler (Efficient)"


@pytest.mark.parametrize(
    ("change", "code", "why"),
    [
        (_rename_the_prompt_s_input, "pipeline.prompt_unset", "prompt"),
        (_take_an_unknown_sampler, "pipeline.no_sampler", "sampler"),
    ],
    ids=["prompt", "sampler"],
)
def test_a_workflow_that_cannot_render_says_why_before_anything_is_in_line(
    workbench, tmp_path, change, code, why
):
    _imported(workbench, tmp_path, _odd(tmp_path, change))

    takes = get_json(workbench.base, "/generate/workflows/takes?workflow=project:song.json")
    assert (takes["prompt"], takes["why"]) == (None, why)
    asked = {"prompt": "doom", "pipeline": "song"}
    for status, answer in (
        _params(workbench),
        _tool(workbench, "list_pipelines", {"pipeline": "song"}),
        _tool(workbench, "generate", asked),
        _tool(workbench, "generate", {**asked, "settings": {"94.bpm": 90}}),
    ):
        assert (status, answer["code"]) == (400, code)
    assert get_json(workbench.base, "/renders")["entries"] == []


def test_a_long_text_among_the_settings_says_how_long_it_is():
    graph = load_workflow(ACE)
    graph["94"]["inputs"]["mood"] = "slow " * 60

    listed = {s["setting"]: s for s in pipeline_settings.listed(graph, None, "song.json")}

    assert (len(str(listed["94.mood"]["value"])), listed["94.mood"].get("length")) == (200, 300)
    assert "length" not in listed["94.keyscale"]


def _takes(workbench, **said):
    body = {"ref": "project:song.json", **said}
    return post_json(workbench.base, "/generate/workflows/takes", body, method="PUT")


def test_where_the_words_go_is_found_said_by_hand_and_found_again(workbench, tmp_path):
    _imported(workbench, tmp_path, ACE)
    path = "/generate/workflows/takes?workflow=project:song.json"
    found = get_json(workbench.base, path)
    assert found["prompt"] == {"input": "94.tags", "by_hand": False}
    assert found["lyrics"] == {"input": "94.lyrics", "by_hand": False}
    assert {"94.tags", "94.lyrics"} <= {each["input"] for each in found["inputs"]}

    status, said = _takes(workbench, prompt="94.lyrics", lyrics="94.tags")
    assert (status, said["prompt"]) == (200, {"input": "94.lyrics", "by_hand": True})

    clients = capture_comfy(workbench, TrackComfyClient)
    asked = {"prompt": "doom", "pipeline": "song", "lyrics": LYRICS}
    _made(workbench, _ok(workbench, "generate", asked)["result"]["job_id"])
    assert (_sent(clients)["94"]["lyrics"], _sent(clients)["94"]["tags"]) == ("doom", LYRICS)

    assert _takes(workbench)[1] == found
    assert not list((workbench.project / "pipelines").glob("*.takes"))


def test_a_workflow_whose_prompt_is_not_found_renders_once_it_is_said(workbench, tmp_path):
    _imported(workbench, tmp_path, _odd(tmp_path, _rename_the_prompt_s_input))
    found = get_json(workbench.base, "/generate/workflows/takes?workflow=project:song.json")
    assert found["prompt"] is None
    assert "94.mood" in {each["input"] for each in found["inputs"]}

    status, said = _takes(workbench, prompt="94.mood")
    assert (status, said["lyrics"]["input"]) == (200, "94.lyrics")
    clients = capture_comfy(workbench, TrackComfyClient)
    asked = {"prompt": "doom", "pipeline": "song"}
    _made(workbench, _ok(workbench, "generate", asked)["result"]["job_id"])
    assert _sent(clients)["94"]["mood"] == "doom"


@pytest.mark.parametrize(
    ("said", "code"),
    [
        ({"prompt": "94.bpm"}, "pipeline.input_unknown"),
        ({"prompt": "7.text"}, "pipeline.input_unknown"),
        ({"prompt": "94.tags", "lyrics": "94.tags"}, "pipeline.input_twice"),
        ({"prompt": "94.lyrics"}, "pipeline.input_twice"),  # where the lyrics are found
        ({"ref": "starter:any.json", "prompt": "94.tags"}, "pipeline.starter_takes"),
    ],
)
def test_an_input_that_cannot_take_the_words_is_refused(workbench, tmp_path, said, code):
    _imported(workbench, tmp_path, ACE)
    status, answer = _takes(workbench, **said)
    assert (status, answer["code"]) == (400, code)


@pytest.mark.parametrize(("source", "exact"), [(ACE, True), (YUE, False)], ids=["ace", "yue"])
def test_a_length_says_whether_it_is_the_song_s_own_or_a_cap(source, exact):
    assert track_knobs(load_workflow(source))["length"]["exact"] is exact


@pytest.mark.parametrize(
    ("source", "words"), [(ACE, ("94", "tags")), (YUE, None)], ids=["ace", "yue"]
)
def test_the_song_starters_render_as_they_are(workbench, source, words):
    """The bundled copies are the samples, plain saves, and render without being imported first."""
    assert (STARTER_DIR / source.name).read_bytes() == source.read_bytes()
    clients = capture_comfy(workbench, TrackComfyClient)
    asked = {"prompt": "sea shanty", "pipeline": f"starter:{source.name}", "lyrics": LYRICS}

    _made(workbench, _ok(workbench, "generate", {**asked, "seed": 7})["result"]["job_id"])

    sent = _sent(clients)
    said = [value for inputs in sent.values() for value in inputs.values()]
    assert "sea shanty" in said and LYRICS in said
    if words:
        assert sent[words[0]][words[1]] == "sea shanty"
