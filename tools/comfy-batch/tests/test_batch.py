import json

import pytest
from test_workflow import custom_sampler_video, img2img, txt2img

from comfy_batch.batch import run_batch
from comfy_batch.workflow import auto_map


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
            "outputs": {
                "9": {
                    "images": [{"filename": f"{prompt_id}.png", "subfolder": "", "type": "output"}]
                }
            }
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


class ScriptedClient(FakeComfyClient):
    """Reports steps and a node, and fails the generations it is told to."""

    def __init__(self, fail: set[int] = frozenset()) -> None:
        super().__init__()
        self.fail = set(fail)

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        if on_node:
            on_node("3")
        if on_progress:
            on_progress(1, 2)
            on_progress(2, 2)
        if len(self.queued) in self.fail:
            raise RuntimeError("CUDA out of memory")
        return super().await_prompt(prompt_id)


def _kinds(events):
    return [e["event"] for e in events]


def test_events_follow_each_generation_from_queued_to_done(tmp_path):
    events: list[dict] = []

    run_batch(
        graph=txt2img(),
        prompts=["a fox"],
        client=ScriptedClient(),
        output_dir=tmp_path / "renders",
        on_event=events.append,
    )

    assert _kinds(events) == ["queued", "submitted", "node", "step", "step", "done"]
    assert events[1]["prompt_id"]
    node = events[2]
    assert node["node"] == "3" and node["class_type"] == "KSampler"
    assert (events[3]["step"], events[3]["steps"]) == (1, 2)
    done = events[-1]
    assert done["images"][0]["saved_as"].endswith("prompt-000_0.png")
    assert done["index"] == 0 and done["prompt_index"] == 0 and done["image_index"] == 0


def test_a_failed_generation_is_recorded_and_the_batch_carries_on(tmp_path):
    events: list[dict] = []

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b", "c"],
        client=ScriptedClient(fail={2}),
        output_dir=tmp_path / "renders",
        on_event=events.append,
        continue_on_error=True,
    )

    assert manifest["count"] == 2
    assert [f["prompt_index"] for f in manifest["failures"]] == [1]
    assert "CUDA out of memory" in manifest["failures"][0]["error"]
    assert _kinds(events).count("failed") == 1
    assert [p.name for p in sorted((tmp_path / "renders").glob("*.png"))] == [
        "prompt-000_0.png",
        "prompt-002_0.png",
    ]


def test_a_failure_before_anything_succeeded_is_raised_even_when_continuing(tmp_path):
    with pytest.raises(RuntimeError, match="out of memory"):
        run_batch(
            graph=txt2img(),
            prompts=["a", "b"],
            client=ScriptedClient(fail={1}),
            output_dir=tmp_path / "renders",
            continue_on_error=True,
        )


def test_a_failure_is_raised_by_default(tmp_path):
    with pytest.raises(RuntimeError):
        run_batch(
            graph=txt2img(),
            prompts=["a", "b"],
            client=ScriptedClient(fail={2}),
            output_dir=tmp_path / "renders",
        )


def test_a_failure_keeps_a_manifest_for_the_images_saved_before_it(tmp_path):
    with pytest.raises(RuntimeError):
        run_batch(
            graph=txt2img(),
            prompts=["a", "b"],
            client=ScriptedClient(fail={2}),
            output_dir=tmp_path / "renders",
        )

    manifest = json.loads((tmp_path / "renders" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["count"] == 1 and "out of memory" in manifest["failed"]


class CtrlCClient(FakeComfyClient):
    """Ctrl+C is pressed while the third generation renders."""

    def __init__(self) -> None:
        super().__init__()
        self.interrupted: list[str] = []

    def await_prompt(self, prompt_id, on_progress=None):
        if len(self.queued) == 3:
            raise KeyboardInterrupt
        return super().await_prompt(prompt_id)

    def interrupt(self, prompt_id):
        self.interrupted.append(prompt_id)
        return "running"


def test_ctrl_c_interrupts_the_generation_and_keeps_a_manifest(tmp_path):
    client = CtrlCClient()

    with pytest.raises(KeyboardInterrupt):
        run_batch(
            graph=txt2img(),
            prompts=["a", "b", "c", "d"],
            client=client,
            output_dir=tmp_path / "renders",
            continue_on_error=True,
        )

    assert client.interrupted == ["job-3"]
    manifest = json.loads((tmp_path / "renders" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["count"] == 2 and manifest["stopped"] is True
    assert "failed" not in manifest


@pytest.mark.parametrize("graph", [img2img(), custom_sampler_video()])
def test_a_size_with_nowhere_to_go_is_reported_and_not_recorded(tmp_path, graph):
    manifest = run_batch(
        graph=graph,
        prompts=["a fox"],
        client=FakeComfyClient(),
        size=(768, 512),
        output_dir=tmp_path / "renders",
    )

    entry = manifest["images"][0]
    assert (entry["width"], entry["height"]) == (None, None)
    assert manifest["settings"]["size"] == [768, 512]
    assert manifest["settings"]["overrides_skipped"] == ["size"]


def test_stopping_ends_the_batch_between_generations_and_keeps_what_was_made(tmp_path):
    asked = {"n": 0}

    def stop_before_the_second():
        asked["n"] += 1
        return asked["n"] > 1

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b", "c"],
        client=ScriptedClient(),
        output_dir=tmp_path / "renders",
        should_stop=stop_before_the_second,
    )

    assert manifest["count"] == 1
    assert manifest["stopped"] is True


def test_each_prompt_can_carry_its_own_override_on_top_of_the_batch_ones(tmp_path):
    client = FakeComfyClient()

    run_batch(
        graph=img2img(),
        prompts=["a", "b", "c"],
        client=client,
        output_dir=tmp_path / "r",
        overrides={"3": {"steps": 9}},
        prompt_overrides=[{"10": {"image": "one.png"}}, None, {"10": {"image": "three.png"}}],
    )

    images = [g["10"]["inputs"]["image"] for g in client.queued]
    assert images == ["one.png", "example.png", "three.png"]  # the saved one where none was given
    assert all(g["3"]["inputs"]["steps"] == 9 for g in client.queued)


def test_a_per_prompt_override_list_must_match_the_prompts(tmp_path):
    with pytest.raises(ValueError, match="prompt_overrides has 1 entries for 2 prompts"):
        run_batch(
            graph=img2img(),
            prompts=["a", "b"],
            client=FakeComfyClient(),
            output_dir=tmp_path / "r",
            prompt_overrides=[None],
        )


def test_a_per_prompt_override_with_no_such_widget_is_reported_once(tmp_path):
    manifest = run_batch(
        graph=img2img(),
        prompts=["a", "b"],
        client=FakeComfyClient(),
        output_dir=tmp_path / "r",
        prompt_overrides=[{"10": {"nope": 1}}, {"10": {"nope": 2}}],
    )

    assert manifest["settings"]["overrides_skipped"] == ["10.nope"]


class ClipAndTrackClient(FakeComfyClient):
    """A workflow that saves a clip with VHS_VideoCombine and a track with SaveAudio."""

    def await_prompt(self, prompt_id, on_progress=None):
        return {
            "outputs": {
                "12": {
                    "gifs": [{"filename": f"{prompt_id}.mp4", "subfolder": "", "type": "output"}]
                },
                "14": {
                    "audio": [
                        {"filename": f"{prompt_id}.flac", "subfolder": "audio", "type": "output"}
                    ]
                },
            }
        }

    def fetch_image(self, filename, subfolder, type):
        return f"bytes of {filename}".encode()


def test_a_batch_saves_clips_and_tracks_and_the_manifest_says_which_is_which(tmp_path):
    out = tmp_path / "renders"

    manifest = run_batch(
        graph=txt2img(), prompts=["a red fox"], client=ClipAndTrackClient(), output_dir=out
    )

    assert sorted(p.name for p in out.iterdir()) == [
        "manifest.json",
        "prompt-000_0.mp4",
        "prompt-000_1.flac",
    ]
    assert (out / "prompt-000_0.mp4").read_bytes() == b"bytes of job-1.mp4"
    assert [(e["media"], e["node_id"]) for e in manifest["images"]] == [
        ("video", "12"),
        ("audio", "14"),
    ]


class StoppableClient(ScriptedClient):
    """Raises Interrupted for the generations it is told to, as ComfyUI does after /interrupt."""

    def __init__(self, interrupt: set[int] = frozenset()) -> None:
        super().__init__()
        self.interrupt = set(interrupt)

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        if len(self.queued) in self.interrupt:
            from comfy_batch import Interrupted

            raise Interrupted(f"{prompt_id} was stopped")
        return super().await_prompt(prompt_id, on_progress, on_node)


def test_an_interrupted_generation_is_aborted_not_failed(tmp_path):
    events: list[dict] = []

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b", "c"],
        client=StoppableClient(interrupt={2}),
        output_dir=tmp_path / "renders",
        on_event=events.append,
    )

    assert manifest["count"] == 2
    assert manifest["aborted"] == 1
    assert "failures" not in manifest
    assert _kinds(events).count("aborted") == 1 and "failed" not in _kinds(events)


def test_a_gate_that_says_stop_ends_the_batch_before_the_next_generation(tmp_path):
    asked: list[int] = []

    def gate(p_index):
        asked.append(p_index)
        return "stop" if p_index == 1 else "go"

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b", "c"],
        client=FakeComfyClient(),
        output_dir=tmp_path / "renders",
        gate=gate,
    )

    assert manifest["count"] == 1 and manifest["stopped"] is True


def test_a_gate_that_skips_a_prompt_reports_it_and_runs_the_rest(tmp_path):
    events: list[dict] = []

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b", "c"],
        images_per_prompt=2,
        client=ScriptedClient(),
        output_dir=tmp_path / "renders",
        on_event=events.append,
        gate=lambda p: "skip" if p == 1 else "go",
    )

    assert manifest["count"] == 4 and manifest["skipped"] == 2
    assert [e["prompt_index"] for e in events if e["event"] == "skipped"] == [1, 1]
    assert "stopped" not in manifest


def test_a_held_prompt_waits_while_the_others_run_and_then_goes_on_when_released(tmp_path):
    held = {"on": True}
    order: list[int] = []

    def gate(p_index):
        return "hold" if p_index == 0 and held["on"] else "go"

    def on_event(event):
        if event["event"] == "queued":
            order.append(event["prompt_index"])
            if event["prompt_index"] == 2:
                held["on"] = False

    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b", "c"],
        client=ScriptedClient(),
        output_dir=tmp_path / "renders",
        on_event=on_event,
        gate=gate,
    )

    assert order == [1, 2, 0]
    assert manifest["count"] == 3
    assert [i["prompt_index"] for i in manifest["images"]] == [1, 2, 0]


def test_a_gate_is_ignored_by_a_dry_run(tmp_path):
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a", "b"],
        dry_run=True,
        output_dir=tmp_path / "renders",
        gate=lambda p: "stop",
    )

    assert manifest["count"] == 2


def test_each_prompt_s_lyrics_reach_its_graph_and_its_entries(tmp_path):
    from test_workflow import music_graph

    client = FakeComfyClient()

    manifest = run_batch(
        graph=music_graph(),
        prompts=["a ballad", "a fanfare"],
        lyrics=["[verse]\nmoss", None],
        client=client,
        output_dir=tmp_path / "renders",
    )

    assert [g["13"]["inputs"]["lyrics"] for g in client.queued] == ["[verse]\nmoss", ""]
    assert [g["13"]["inputs"]["caption"] for g in client.queued] == ["a ballad", "a fanfare"]
    assert manifest["images"][0]["lyrics"] == "[verse]\nmoss"
    assert "lyrics" not in manifest["images"][1]
    assert manifest["auto_map"]["lyrics_widget"] == "lyrics"


def test_a_lyrics_list_must_match_the_prompts(tmp_path):
    with pytest.raises(ValueError, match="lyrics has 1 entries for 2 prompts"):
        run_batch(
            graph=txt2img(),
            prompts=["a", "b"],
            lyrics=["x"],
            client=FakeComfyClient(),
            output_dir=tmp_path / "r",
        )


def test_lyrics_a_picture_workflow_cannot_take_are_not_recorded(tmp_path):
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a fox"],
        lyrics=["la la"],
        client=FakeComfyClient(),
        output_dir=tmp_path / "renders",
    )

    assert "lyrics" not in manifest["images"][0]


def test_a_comfyui_that_stopped_answering_ends_the_batch_even_when_continuing(tmp_path):
    from comfy_batch import Unreachable

    class DiesOnTheSecond(ScriptedClient):
        def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
            if len(self.queued) == 2:
                raise Unreachable("ComfyUI stopped answering")
            return super().await_prompt(prompt_id)

    client = DiesOnTheSecond()
    with pytest.raises(Unreachable):
        run_batch(
            graph=txt2img(),
            prompts=["a", "b", "c"],
            client=client,
            output_dir=tmp_path / "renders",
            continue_on_error=True,
        )
    assert len(client.queued) == 2


def test_the_manifest_names_its_files_with_slashes_and_lf(tmp_path):
    prompts = tmp_path / "prompts" / "deer.json"
    out = tmp_path / "renders" / "deer"
    manifest = run_batch(
        graph=txt2img(),
        prompts=["a fox"],
        client=FakeComfyClient(),
        output_dir=out,
        prompts_file=str(prompts),
    )

    raw = (out / "manifest.json").read_bytes()
    assert b"\r\n" not in raw and b"\\\\" not in raw
    assert manifest["source"]["prompts_file"] == "../../prompts/deer.json"
    assert manifest["images"][0]["saved_as"] == (out / "prompt-000_0.png").as_posix()
