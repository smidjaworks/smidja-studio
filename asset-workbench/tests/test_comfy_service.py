import json

import pytest

from asset_workbench.services.comfy_service import ComfyService, pipeline_type
from asset_workbench.services.settings_service import SettingsService

IMAGE_GRAPH = {
    "3": {"class_type": "KSampler", "inputs": {"seed": 0, "positive": ["6", 0], "latent_image": ["5", 0]}},
    "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "x"}},
    "9": {"class_type": "SaveImage", "inputs": {"images": ["3", 0]}},
}
VIDEO_GRAPH = {**IMAGE_GRAPH, "10": {"class_type": "VHS_VideoCombine", "inputs": {"images": ["3", 0]}}}
MUSIC_GRAPH = {
    "1": {"class_type": "KSampler", "inputs": {"seed": 0, "positive": ["2", 0], "latent_image": ["3", 0]}},
    "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "x"}},
    "3": {"class_type": "EmptyLatentAudio", "inputs": {"seconds": 10}},
    "9": {"class_type": "SaveAudio", "inputs": {"audio": ["1", 0]}},
}


def _write(path, graph):
    path.write_text(json.dumps(graph), encoding="utf-8")
    return path


def test_pipeline_type_reads_the_kind_off_the_output_nodes(tmp_path):
    assert pipeline_type(_write(tmp_path / "i.json", IMAGE_GRAPH)) == "image"
    assert pipeline_type(_write(tmp_path / "v.json", VIDEO_GRAPH)) == "video"
    assert pipeline_type(_write(tmp_path / "m.json", MUSIC_GRAPH)) == "music"


def test_pipeline_type_of_an_unreadable_file_is_image(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    assert pipeline_type(bad) == "image"


def _service(path, workflow_dir=None):
    settings_data = {"workflow_dir": str(workflow_dir) if workflow_dir else None}
    (path).write_text(json.dumps(settings_data), encoding="utf-8")
    return ComfyService(SettingsService(path), factory=lambda s: object())


def test_workflows_carry_their_pipeline_type(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    _write(workflows / "flux.json", IMAGE_GRAPH)
    _write(workflows / "wan.json", VIDEO_GRAPH)

    service = _service(tmp_path / "settings.json", workflows)
    by_name = {w["name"]: w["type"] for w in service.workflows()}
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


def test_import_refuses_a_ui_format_export(tmp_path):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    ui = tmp_path / "ui.json"
    ui.write_text(json.dumps({"nodes": [], "links": []}), encoding="utf-8")

    service = _service(tmp_path / "settings.json", workflows)
    with pytest.raises(ValueError, match="API-format"):
        service.import_workflow(ui)
