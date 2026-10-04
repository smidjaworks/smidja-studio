import json

from comfy_batch.batch import run_batch
from comfy_batch.workflow import auto_map
from test_workflow import txt2img


class FakeComfyClient:
    """A stand-in for ComfyClient that records queues and returns tiny images."""

    host = "http://fake:8188"

    def __init__(self) -> None:
        self.queued: list[dict] = []

    def queue(self, graph):
        self.queued.append(graph)
        return f"job-{len(self.queued)}"

    def await_prompt(self, prompt_id, on_progress=None):
        return {
            "outputs": {"9": {"images": [{"filename": f"{prompt_id}.png", "subfolder": "", "type": "output"}]}}
        }

    def fetch_image(self, filename, subfolder, type):
        return b"\x89PNG-bytes"


def test_a_real_batch_queues_each_prompt_and_saves_the_images(tmp_path):
    client = FakeComfyClient()
    out = tmp_path / "renders"

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a red fox", "a blue fox"],
        client=client,
        images_per_prompt=2,
        output_dir=out,
    )

    # 2 prompts x 2 images = 4 queues, 4 saved files
    assert len(client.queued) == 4
    assert manifest["count"] == 4
    saved = sorted(p.name for p in out.glob("*.png"))
    assert saved == ["prompt-000_0.png", "prompt-000_1.png", "prompt-001_0.png", "prompt-001_1.png"]
    # the prompt reached the graph that was queued
    node_map = auto_map(txt2img())
    assert client.queued[0][node_map.positive]["inputs"]["text"] == "a red fox"


def test_the_manifest_records_the_map_settings_and_seeds(tmp_path):
    client = FakeComfyClient()
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a fox"],
        client=client,
        base_seed=100,
        seed_strategy="increment",
        images_per_prompt=3,
        size=(768, 768),
        output_dir=tmp_path / "renders",
        workflow_name="flux.json",
    )

    assert manifest["auto_map"]["positive"] == "6"
    assert manifest["settings"]["size"] == [768, 768]
    assert [img["seed"] for img in manifest["images"]] == [100, 101, 102]
    on_disk = json.loads((tmp_path / "renders" / "manifest.json").read_text(encoding="utf-8"))
    assert on_disk == manifest


def test_overrides_patch_every_queued_graph_and_the_manifest_records_them(tmp_path):
    client = FakeComfyClient()
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a fox", "a hound"],
        overrides={"3": {"steps": 40, "cfg": 5.5}, "7": {"text": "blurry, extra limbs"}},
        client=client,
        output_dir=tmp_path / "renders",
    )

    # both overrides reached every queued graph
    for queued in client.queued:
        assert queued["3"]["inputs"]["steps"] == 40
        assert queued["3"]["inputs"]["cfg"] == 5.5
        assert queued["7"]["inputs"]["text"] == "blurry, extra limbs"
    assert manifest["settings"]["overrides"] == {
        "3": {"steps": 40, "cfg": 5.5},
        "7": {"text": "blurry, extra limbs"},
    }
    assert manifest["settings"]["overrides_skipped"] == []


def test_an_override_with_no_such_widget_is_skipped_not_applied(tmp_path):
    client = FakeComfyClient()
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a fox"],
        overrides={"3": {"steps": 30, "guidance": 3.5}},  # KSampler has no guidance
        client=client,
        output_dir=tmp_path / "renders",
    )

    assert client.queued[0]["3"]["inputs"]["steps"] == 30
    assert "guidance" not in client.queued[0]["3"]["inputs"]
    assert manifest["settings"]["overrides"] == {"3": {"steps": 30}}
    assert manifest["settings"]["overrides_skipped"] == ["3.guidance"]


def test_a_dry_run_plans_without_a_client_or_any_writes(tmp_path):
    out = tmp_path / "renders"
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a fox", "a hound"],
        images_per_prompt=2,
        output_dir=out,
        dry_run=True,
    )

    assert manifest["count"] == 4
    assert all(img["would_queue"] for img in manifest["images"])
    assert "prompt_id" not in manifest["images"][0]
    assert not out.exists()
