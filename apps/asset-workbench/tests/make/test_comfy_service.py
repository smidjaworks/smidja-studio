import json
from pathlib import Path

import pytest
from conftest import SAMPLES

from asset_workbench.services.comfy_service import (
    ComfyService,
    StoppableClient,
    guess_kind,
    read_shape,
)
from asset_workbench.services.pipeline_takes import said, takes_file
from asset_workbench.services.settings_service import SettingsService
from comfy_batch import ComfyError, Interrupted
from sprite_workbench.refusals import Conflict

IMAGE_GRAPH = {
    "3": {
        "class_type": "KSampler",
        "inputs": {"seed": 0, "positive": ["6", 0], "latent_image": ["5", 0]},
    },
    "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "x"}},
    "9": {"class_type": "SaveImage", "inputs": {"images": ["3", 0]}},
}
VIDEO_GRAPH = {
    **IMAGE_GRAPH,
    "10": {"class_type": "VHS_VideoCombine", "inputs": {"images": ["3", 0]}},
}
AUDIO_GRAPH = {
    "1": {
        "class_type": "KSampler",
        "inputs": {"seed": 0, "positive": ["2", 0], "latent_image": ["3", 0]},
    },
    "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "x"}},
    "3": {"class_type": "EmptyLatentAudio", "inputs": {"seconds": 10}},
    "9": {"class_type": "SaveAudio", "inputs": {"audio": ["1", 0]}},
}


def _write(path, graph):
    path.write_text(json.dumps(graph), encoding="utf-8")
    return path


def test_the_guess_names_the_node_that_decided_it(tmp_path):
    assert guess_kind(_write(tmp_path / "i.json", IMAGE_GRAPH)) == ("image", "SaveImage")
    assert guess_kind(_write(tmp_path / "v.json", VIDEO_GRAPH)) == ("video", "VHS_VideoCombine")
    assert guess_kind(_write(tmp_path / "m.json", AUDIO_GRAPH)) == ("audio", "SaveAudio")
    reader = {
        "1": {"class_type": "LoadImage", "inputs": {}},
        "2": {"class_type": "TextGenerate", "inputs": {}},
    }
    assert guess_kind(_write(tmp_path / "t.json", reader)) == ("text", "TextGenerate")
    nothing_saves = {"3": IMAGE_GRAPH["3"]}
    assert guess_kind(_write(tmp_path / "n.json", nothing_saves)) == ("image", None)


def test_the_kind_of_an_unreadable_file_is_image(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    assert guess_kind(bad) == ("image", None)


def _service(path, workflow_dir=None):
    settings_data = {"workflow_dir": str(workflow_dir) if workflow_dir else None}
    (path).write_text(json.dumps(settings_data), encoding="utf-8")
    return ComfyService(SettingsService(path), factory=lambda s: object())


@pytest.mark.parametrize(
    ("host", "asked"), [("http://127.0.0.1:8188", 1), ("http://studio-pc:8188", 0)]
)
def test_only_the_comfyui_on_this_computer_is_asked_to_free_its_memory(tmp_path, host, asked):
    freed: list[str] = []

    class Client:
        def free_memory(self, timeout):
            freed.append(host)
            raise ComfyError("could not reach ComfyUI")  # it goes on without

    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"comfy_host": host}), encoding="utf-8")
    ComfyService(SettingsService(path), factory=lambda told: Client()).let_go_of_memory()
    assert len(freed) == asked


def test_every_comfyui_on_this_computer_is_waited_for_until_it_let_go(tmp_path, monkeypatch):
    monkeypatch.setattr("asset_workbench.services.comfy_service.FREE_LOOK_S", 0)
    here, other, away = "http://127.0.0.1:8188", "http://127.0.0.1:8189", "http://studio-pc:8188"
    room = {here: [2, 9, 12, 12, 12], other: [12, 12, 12]}
    freed: list[str] = []

    class Client:
        def __init__(self, host):
            self.host = host

        def free_memory(self, timeout):
            freed.append(self.host)

        def system_stats(self, timeout):
            return {"devices": [{"vram_free": room[self.host].pop(0) * 2**30}]}

    path = tmp_path / "settings.json"
    hosts = [{"id": str(at), "name": url, "url": url} for at, url in enumerate((here, other, away))]
    path.write_text(json.dumps({"comfy_host": away, "comfy_hosts": hosts}), encoding="utf-8")
    service = ComfyService(SettingsService(path), factory=lambda told: Client(told["comfy_host"]))
    service.let_go_of_memory()
    assert freed == [here, other]
    assert room == {here: [12], other: [12]}


def test_workflows_carry_their_pipeline_type(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "flux.json", IMAGE_GRAPH)
    _write(workflows / "wan.json", VIDEO_GRAPH)

    service = _service(tmp_path / "settings.json", workflows)
    by_name = {w["name"]: w["type"] for w in service.workflows() if w["scope"] == "global"}
    assert by_name == {"flux.json": "image", "wan.json": "video"}


def test_import_copies_a_preset_into_the_workflow_folder(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    src = _write(tmp_path / "downloaded.json", IMAGE_GRAPH)

    service = _service(tmp_path / "settings.json", workflows)
    entry = service.import_workflow(src)

    assert (workflows / "downloaded.json").is_file()
    assert entry["name"] == "downloaded.json"
    assert entry["type"] == "image"


def test_import_without_a_folder_set_creates_a_managed_one(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path / "home"))
    src = _write(tmp_path / "downloaded.json", IMAGE_GRAPH)

    service = _service(tmp_path / "settings.json", None)
    entry = service.import_workflow(src)

    managed = tmp_path / "home" / "workflows"
    assert (managed / "downloaded.json").is_file()
    assert entry["path"] == str(managed / "downloaded.json")


def test_import_refuses_an_empty_canvas(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    ui = tmp_path / "ui.json"
    ui.write_text(json.dumps({"nodes": [], "links": []}), encoding="utf-8")

    service = _service(tmp_path / "settings.json", workflows)
    with pytest.raises(ValueError, match="API Format") as refused:
        service.import_workflow(ui)
    assert refused.value.code == "pipeline.not_api_format"
    assert list(workflows.iterdir()) == []


def test_import_refuses_a_graph_the_scope_holds_already_under_any_name(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    service = _service(tmp_path / "settings.json", workflows)
    service.import_workflow(_write(tmp_path / "flux.json", IMAGE_GRAPH))

    # The same graph again, under another name and with its keys in another order.
    shuffled = {
        node_id: dict(reversed(list(node.items())))
        for node_id, node in reversed(list(IMAGE_GRAPH.items()))
    }
    again = tmp_path / "flux-again.json"
    again.write_text(json.dumps(shuffled, indent=2), encoding="utf-8")
    assert again.read_text(encoding="utf-8") != (workflows / "flux.json").read_text(
        encoding="utf-8"
    )
    for src in (tmp_path / "flux.json", again):
        with pytest.raises(FileExistsError, match=r"here already as flux\.json") as refused:
            service.import_workflow(src)
        assert (refused.value.code, refused.value.params) == (
            "pipeline.exists",
            {"name": "flux.json"},
        )
    assert sorted(p.name for p in workflows.iterdir()) == ["flux.json"]


def test_import_takes_a_different_graph_of_a_taken_name_beside_it(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    service = _service(tmp_path / "settings.json", workflows)
    service.import_workflow(_write(tmp_path / "flux.json", IMAGE_GRAPH))

    other = tmp_path / "other"
    other.mkdir()
    entry = service.import_workflow(_write(other / "flux.json", VIDEO_GRAPH))

    assert entry["name"] == "flux-2.json"
    assert sorted(p.name for p in workflows.iterdir()) == ["flux-2.json", "flux.json"]


def test_a_graph_held_in_one_scope_can_still_be_copied_into_the_other(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    project = tmp_path / "proj"
    project.mkdir()
    service = _service(tmp_path / "settings.json", workflows)
    held = service.import_workflow(_write(tmp_path / "flux.json", IMAGE_GRAPH))

    copied = service.import_workflow(Path(held["path"]), "project", project)

    assert copied["ref"] == "project:flux.json"
    with pytest.raises(FileExistsError):
        service.import_workflow(Path(held["path"]), "project", project)


def test_a_copy_into_the_other_scope_brings_what_was_said_by_hand(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    project = tmp_path / "proj"
    project.mkdir()
    service = _service(tmp_path / "settings.json", workflows)
    held = Path(service.import_workflow(_write(tmp_path / "flux.json", IMAGE_GRAPH))["path"])
    service.set_kind("global:flux.json", "video")
    takes_file(held).write_text('{"prompt": "6.text"}', encoding="utf-8")

    copied = service.import_workflow(held, "project", project)

    assert (copied["type"], copied["set_by_hand"]) == ("video", True)
    assert said(Path(copied["path"])) == {"prompt": "6.text"}


def test_workflows_are_listed_by_scope_with_the_bundled_starter_last(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "flux.json", IMAGE_GRAPH)
    project = tmp_path / "proj"
    (project / "pipelines").mkdir(parents=True)
    _write(project / "pipelines" / "mine.json", IMAGE_GRAPH)

    service = _service(tmp_path / "settings.json", workflows)
    refs = [w["ref"] for w in service.workflows(project)]

    assert refs[:2] == ["project:mine.json", "global:flux.json"]
    assert refs[-1].startswith("starter:")


def test_importing_into_the_project_leaves_the_global_folder_alone(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    src = _write(tmp_path / "new.json", IMAGE_GRAPH)
    project = tmp_path / "proj"
    project.mkdir()

    service = _service(tmp_path / "settings.json", workflows)
    entry = service.import_workflow(src, "project", project)

    assert entry["ref"] == "project:new.json"
    assert (project / "pipelines" / "new.json").is_file()
    assert list(workflows.iterdir()) == []


def test_a_bare_name_resolves_the_project_copy_before_the_global_one(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "a.json", IMAGE_GRAPH)
    project = tmp_path / "proj"
    (project / "pipelines").mkdir(parents=True)
    _write(project / "pipelines" / "a.json", VIDEO_GRAPH)

    service = _service(tmp_path / "settings.json", workflows)

    assert service.resolve_workflow("a.json", project).parent.name == "pipelines"
    assert service.resolve_workflow("global:a.json", project).parent == workflows.resolve()


def test_a_ref_cannot_climb_out_of_its_folder(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(tmp_path / "secret.json", IMAGE_GRAPH)
    service = _service(tmp_path / "settings.json", workflows)

    with pytest.raises(ValueError, match="no such workflow"):
        service.resolve_workflow("global:../secret.json")


def test_removing_deletes_a_preset_but_refuses_a_starter(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "gone.json", IMAGE_GRAPH)
    service = _service(tmp_path / "settings.json", workflows)

    service.remove_workflow("global:gone.json")
    assert not (workflows / "gone.json").exists()
    with pytest.raises(ValueError, match="starters"):
        service.remove_workflow("starter:image_qwen_image_2_1_edit.json")


def test_a_ref_to_a_file_that_is_not_a_preset_resolves_to_nothing_and_removes_nothing(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    (workflows / "notes.txt").write_text("mine", encoding="utf-8")
    (workflows / "kept.json.kind").write_text("video", encoding="utf-8")
    service = _service(tmp_path / "settings.json", workflows)

    for ref in ("global:notes.txt", "global:kept.json.kind"):
        with pytest.raises(ValueError, match="no such workflow"):
            service.remove_workflow(ref)
        with pytest.raises(ValueError, match="no such workflow"):
            service.set_kind(ref, "image")
    assert (workflows / "notes.txt").read_text(encoding="utf-8") == "mine"
    assert (workflows / "kept.json.kind").exists()


def test_importing_into_a_project_needs_a_project(tmp_path):
    service = _service(tmp_path / "settings.json", tmp_path)
    with pytest.raises(Conflict) as refused:
        service.import_workflow(_write(tmp_path / "x.json", IMAGE_GRAPH), "project")
    assert refused.value.code == "project.none_open"


def test_a_kind_set_by_hand_wins_over_the_guess_and_can_be_cleared(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "odd.json", IMAGE_GRAPH)
    service = _service(tmp_path / "settings.json", workflows)

    entry = service.set_kind("global:odd.json", "video")
    assert (entry["type"], entry["guessed"], entry["because"], entry["set_by_hand"]) == (
        "video",
        "image",
        "SaveImage",
        True,
    )
    assert (workflows / "odd.json.kind").read_text(encoding="utf-8").strip() == "video"
    # The marker is not a preset of its own.
    assert [w["name"] for w in service.workflows() if w["scope"] == "global"] == ["odd.json"]

    entry = service.set_kind("global:odd.json", None)
    assert (entry["type"], entry["set_by_hand"]) == ("image", False)
    assert not (workflows / "odd.json.kind").exists()


def test_a_kind_is_refused_for_a_starter_and_when_it_is_not_one_of_the_four(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "odd.json", IMAGE_GRAPH)
    service = _service(tmp_path / "settings.json", workflows)

    with pytest.raises(ValueError, match="starter"):
        service.set_kind("starter:image_qwen_image_2_1_edit.json", "video")
    with pytest.raises(ValueError, match="image, video, audio, text"):
        service.set_kind("global:odd.json", "music")


def test_removing_a_preset_takes_its_kind_with_it(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "odd.json", IMAGE_GRAPH)
    service = _service(tmp_path / "settings.json", workflows)
    service.set_kind("global:odd.json", "audio")

    service.remove_workflow("global:odd.json")
    assert list(workflows.iterdir()) == []

    # A new preset of the same name starts from its own guess, not the old kind.
    (workflows / "odd.json.kind").write_text("audio", encoding="utf-8")
    entry = service.import_workflow(_write(tmp_path / "odd.json", IMAGE_GRAPH))
    assert (entry["type"], entry["set_by_hand"]) == ("image", False)


def test_the_shape_of_a_render_is_read_off_the_graph_naming_each_node(tmp_path):
    video = {
        "5": {
            "class_type": "EmptyHunyuanLatentVideo",
            "inputs": {"width": 832, "height": 480, "length": 81},
        },
        "12": {
            "class_type": "VHS_VideoCombine",
            "inputs": {"frame_rate": 16, "format": "video/h264-mp4"},
        },
    }
    shape = read_shape(_write(tmp_path / "v.json", video), "video")
    assert shape == [
        {"label": "size", "value": "832×480", "source": "EmptyHunyuanLatentVideo"},
        {
            "label": "length",
            "value": "81 frames at 16 fps ≈ 5.1 s",
            "source": "EmptyHunyuanLatentVideo, VHS_VideoCombine",
        },
        {"label": "saves as", "value": "mp4 (h264)", "source": "VHS_VideoCombine"},
    ]
    assert read_shape(_write(tmp_path / "m.json", AUDIO_GRAPH), "audio") == [
        {"label": "length", "value": "10 s", "source": "EmptyLatentAudio"},
        {"label": "saves as", "value": "flac", "source": "SaveAudio"},
    ]


def test_a_wired_value_is_left_out_of_the_shape_rather_than_guessed(tmp_path):
    wired = {
        **IMAGE_GRAPH,
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": ["20", 0], "height": 512}},
    }
    assert read_shape(_write(tmp_path / "w.json", wired), "image") == [
        {"label": "saves as", "value": "png", "source": "SaveImage"}
    ]


@pytest.mark.parametrize(
    ("export", "title"),
    [
        ("image_qwen_image_2_1_edit.json", "qwen image 2.1 · image to image"),
        ("video_minimax_h3_image_to_video.json", "minimax h3 fl2va · image to video"),
        ("audio_minimax_music_3_text_to_song.json", "minimax music3 · text to song"),
        ("text_qwen3vl_4b_describe_image.json", "qwen3vl 4b · describe image"),
    ],
)
def test_a_preset_is_titled_by_the_model_its_loader_names_and_its_task(export, title):
    assert ComfyService._entry(SAMPLES / "workflows" / export, "global")["title"] == title


def test_a_preset_whose_loader_names_no_model_is_titled_by_its_file(tmp_path):
    entry = ComfyService._entry(_write(tmp_path / "my-flux.json", IMAGE_GRAPH), "global")
    assert (entry["model"], entry["title"]) == (None, "my-flux")
    checkpoint = {
        **IMAGE_GRAPH,
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "sdxl/sd_xl_base_1.0.safetensors"},
        },
    }
    entry = ComfyService._entry(_write(tmp_path / "x.json", checkpoint), "global")
    assert (entry["model"], entry["title"]) == ("sd xl base 1.0", "sd xl base 1.0 · text to image")


def test_a_client_stopped_while_comfyui_takes_its_prompt_interrupts_that_prompt():
    class Slow:
        interrupted: list[str] = []

        def queue(self, graph):
            stoppable.stop()
            return "job-1"

        def interrupt(self, prompt_id):
            self.interrupted.append(prompt_id)
            return "running"

    client = Slow()
    stoppable = StoppableClient(client)

    with pytest.raises(Interrupted):
        stoppable.queue({})

    assert client.interrupted == ["job-1"]
