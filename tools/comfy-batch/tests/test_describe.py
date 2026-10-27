import json
from pathlib import Path

import pytest
from conftest import PNG_1x1

from comfy_batch.client import ComfyClient, ComfyError, collect_text
from comfy_batch.describe import describe_image, describe_workflow_ok, patch_describe

DESCRIBE = {
    "5": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl.safetensors"}},
    "6": {
        "class_type": "TextGenerate",
        "inputs": {
            "prompt": "what's in the images",
            "max_length": 512,
            "sampling_mode.temperature": 0.7,
            "sampling_mode.seed": 0,
            "clip": ["5", 0],
            "image": ["8", 0],
        },
    },
    "7": {"class_type": "PreviewAny", "inputs": {"source": ["6", 0]}},
    "8": {"class_type": "LoadImage", "inputs": {"image": "example.png"}},
}


def test_collect_text_reads_the_text_a_preview_node_reports():
    entry = {"outputs": {"7": {"text": ["subject: a fox"]}, "9": {"images": []}}}
    assert collect_text(entry) == ["subject: a fox"]


def test_collect_text_skips_blank_strings_and_accepts_a_bare_string():
    assert collect_text({"outputs": {"7": {"text": ["  ", "a"]}, "8": {"text": "b"}}}) == ["a", "b"]


def test_patch_describe_sets_the_picture_the_question_and_the_sampling_without_touching_the_original():
    patched = patch_describe(
        DESCRIBE,
        image="fox.png",
        instruction="list the palette",
        seed=7,
        temperature=0.2,
        max_length=128,
    )

    assert patched["8"]["inputs"]["image"] == "fox.png"
    inputs = patched["6"]["inputs"]
    assert inputs["prompt"] == "list the palette"
    assert (
        inputs["sampling_mode.seed"],
        inputs["sampling_mode.temperature"],
        inputs["max_length"],
    ) == (7, 0.2, 128)
    assert DESCRIBE["8"]["inputs"]["image"] == "example.png"


def test_patch_describe_leaves_a_sampling_input_the_node_does_not_have():
    graph = json.loads(json.dumps(DESCRIBE))
    del graph["6"]["inputs"]["sampling_mode.seed"]
    assert (
        "sampling_mode.seed"
        not in patch_describe(graph, image="a.png", instruction="x", seed=3)["6"]["inputs"]
    )


def test_a_workflow_without_a_text_node_or_a_picture_slot_is_refused_with_the_reason():
    no_text = {k: v for k, v in DESCRIBE.items() if k != "6"}
    no_image = {k: v for k, v in DESCRIBE.items() if k != "8"}
    assert "TextGenerate" in describe_workflow_ok(no_text)
    assert "Load Image" in describe_workflow_ok(no_image)
    assert describe_workflow_ok(DESCRIBE) is None
    with pytest.raises(ValueError, match="TextGenerate"):
        patch_describe(no_text, image="a.png", instruction="x")


def test_describe_image_uploads_runs_and_returns_the_text(comfy_server):
    host = comfy_server(outputs={"7": {"text": ["style: pixel art"]}})
    client = ComfyClient(host, timeout=15)

    text = describe_image(client, DESCRIBE, PNG_1x1, "fox.png", "what style?")

    assert text == "style: pixel art"
    assert comfy_server.uploads[-1]["name"] == "fox.png"


def test_describe_image_says_so_when_the_workflow_produced_no_text(comfy_server):
    host = comfy_server(
        outputs={"9": {"images": [{"filename": "a.png", "subfolder": "", "type": "output"}]}}
    )
    with pytest.raises(ComfyError, match="no text"):
        describe_image(ComfyClient(host, timeout=15), DESCRIBE, PNG_1x1, "fox.png", "x")


def test_the_sample_describe_workflow_can_describe():
    sample = (
        Path(__file__).resolve().parents[3]
        / "samples"
        / "workflows"
        / "text_qwen3vl_4b_describe_image.json"
    )
    assert describe_workflow_ok(json.loads(sample.read_text(encoding="utf-8"))) is None


class _Scripted:
    """A client that answers each run from a list, recording the thinking value it was asked with."""

    def __init__(self, answers):
        self.answers, self.asked = list(answers), []

    def upload_image(self, data, filename):
        return filename

    def queue(self, graph):
        self.asked.append(graph["6"]["inputs"].get("thinking"))
        return f"job-{len(self.asked)}"

    def await_prompt(self, prompt_id, on_progress=None, on_node=None):
        return {"outputs": {"7": {"text": [self.answers.pop(0)]}}}


def _thinking_graph(on):
    graph = json.loads(json.dumps(DESCRIBE))
    graph["6"]["inputs"]["thinking"] = on
    return graph


def test_an_empty_answer_with_thinking_off_is_asked_again_with_it_on():
    client = _Scripted(["", "subject: a fox"])

    text = describe_image(client, _thinking_graph(False), PNG_1x1, "fox.png", "x")

    assert text == "subject: a fox"
    assert client.asked == [False, True]


def test_an_answer_with_thinking_off_is_not_asked_twice():
    client = _Scripted(["subject: a fox"])

    describe_image(client, _thinking_graph(False), PNG_1x1, "fox.png", "x")

    assert client.asked == [False]


def test_still_nothing_with_thinking_on_says_so_without_asking_a_third_time():
    client = _Scripted(["", ""])

    with pytest.raises(ComfyError, match="no text"):
        describe_image(client, _thinking_graph(False), PNG_1x1, "fox.png", "x")

    assert client.asked == [False, True]


def test_a_node_whose_thinking_is_already_on_is_not_retried():
    client = _Scripted([""])

    with pytest.raises(ComfyError, match="no text"):
        describe_image(client, _thinking_graph(True), PNG_1x1, "fox.png", "x")

    assert client.asked == [True]
