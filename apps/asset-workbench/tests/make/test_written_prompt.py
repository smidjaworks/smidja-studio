"""A pipeline's own enhancer writing the whole prompt from a change, read before it renders
(``POST /generate/written-prompt``), and an edit sent with it (``written``)."""

import json
from pathlib import Path

from conftest import capture_comfy, get_json, post_json, render

from make.test_render_queue import _ended
from make.test_source_images import edit_with_reference

# What the enhancer answers on a real ComfyUI: JSON, with a thought closed that was never opened.
ANSWER = '</think>\n\n{"edit_instruction": "The same fox, now holding a tall wooden staff."}'
WRITTEN = "The same fox, now holding a tall wooden staff."


def writing_graph(enhancer="TextGenerate") -> dict:
    """An edit pipeline of a picture and a reference, whose words go through an enhancer."""
    graph = edit_with_reference()
    graph["30"] = {
        "class_type": enhancer,
        "inputs": {"prompt": "x", "thinking": True, "sampling_mode.seed": 3, "image": ["23", 0]},
    }
    graph["31"] = {
        "class_type": "ComfySwitchNode",
        "inputs": {"switch": True, "on_true": ["30", 0], "on_false": "Replace costumes"},
    }
    graph["6"]["inputs"]["text"] = ["31", 0]
    return graph


def writing_pipeline(workbench, tmp_path, name="writes.json", enhancer="TextGenerate") -> str:
    path = tmp_path / name
    path.write_text(json.dumps(writing_graph(enhancer)), encoding="utf-8")
    _, data = post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    return data["imported"]["ref"]


def _edit(workbench, **body):
    status, data = post_json(workbench.base, "/renders", {"kind": "edit", "body": body})
    assert status == 200, data
    done = _ended(workbench, data["render"]["id"])
    assert done["state"] == "done", done
    images = get_json(workbench.base, "/generate/images.json")["images"]
    return next(one for one in images if one["id"] == done["result"]["run_image_ids"][0])


def test_the_pipeline_writes_a_prompt_from_the_change_and_renders_nothing(
    workbench, tmp_path, monkeypatch
):
    first = render(workbench)[0]
    ref = writing_pipeline(workbench, tmp_path)
    held = get_json(workbench.base, "/generate/images.json")["images"]
    clients = capture_comfy(workbench)
    monkeypatch.setattr("conftest.FakeComfyClient.answer", ANSWER, raising=False)

    status, data = post_json(
        workbench.base,
        "/generate/written-prompt",
        {"workflow": ref, "image": first["id"], "instruction": " holding a staff "},
    )

    assert (status, data) == (200, {"written": WRITTEN}), data
    [graph] = [graph for client in clients for graph in client.graphs]
    assert not {"KSampler", "SaveImage"} & {node["class_type"] for node in graph.values()}
    asked = graph["30"]["inputs"]
    assert (asked["prompt"], asked["thinking"]) == ("holding a staff", False)
    # Without slots every picture node takes the picture, as in the edit itself.
    assert graph["20"]["inputs"]["image"] == graph["21"]["inputs"]["image"] != "example.png"
    assert get_json(workbench.base, "/generate/images.json")["images"] == held


def test_a_reference_left_empty_is_not_shown_to_the_enhancer(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = writing_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)
    body = {"workflow": ref, "image": first["id"], "instruction": "red", "slots": {"21": "none"}}
    status, data = post_json(workbench.base, "/generate/written-prompt", body)
    assert status == 200, data
    graph = clients[-1].graphs[-1]
    assert "21" not in graph and "images.image1" not in graph["23"]["inputs"]


def test_what_cannot_write_is_refused(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    other = writing_pipeline(workbench, tmp_path, "other.json", enhancer="PromptEnhancer")
    ask = {"workflow": other, "image": first["id"], "instruction": "red"}

    def code(body) -> tuple[int, str]:
        status, data = post_json(workbench.base, "/generate/written-prompt", body)
        return status, data["code"]

    assert code(ask) == (400, "written.no_enhancer")
    ref = writing_pipeline(workbench, tmp_path)
    assert code({**ask, "workflow": ref, "image": "gone"}) == (400, "render.not_held")
    assert code({**ask, "workflow": ref, "slots": {"99": "none"}}) == (
        400,
        "generate.unknown_source_node",
    )


def test_an_edit_sends_exactly_the_written_prompt_and_keeps_both(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = writing_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    made = _edit(
        workbench, workflow=ref, images=[first["id"]], instruction="a staff", written=WRITTEN
    )

    switch = clients[-1].graphs[-1]["31"]["inputs"]
    assert (switch["switch"], switch["on_false"]) == (False, WRITTEN)
    assert (made["prompt"], made["edit"]["instruction"]) == ("a staff", "a staff")
    assert made["params"]["made_with"]["written"] == WRITTEN
    # Its whole prompt is the one written, so a variant of it starts from that.
    own = get_json(workbench.base, "/generate/own-prompt?render=" + made["id"])
    assert own == {"prompt": WRITTEN, "origin": "own"}


def test_again_sends_the_written_prompt_unless_the_words_change(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = writing_pipeline(workbench, tmp_path)
    made = _edit(
        workbench, workflow=ref, images=[first["id"]], instruction="a staff", written=WRITTEN
    )

    def again(**body):
        status, data = post_json(
            workbench.base, "/generate/again", {"render": made["id"], "seed": 9, **body}
        )
        assert status == 200, data
        done = _ended(workbench, data["render"]["id"])
        images = get_json(workbench.base, "/generate/images.json")["images"]
        found = next(one for one in images if one["id"] == done["result"]["run_image_ids"][0])
        return found["params"]["made_with"].get("written")

    assert again() == WRITTEN
    assert again(prompt="a staff") == WRITTEN
    assert again(prompt="a sword") is None


def test_a_written_prompt_is_for_one_picture_of_a_pipeline_that_writes(workbench, tmp_path):
    one, two = render(workbench, count=2)[:2]
    ref = writing_pipeline(workbench, tmp_path)
    plain = Path(tmp_path / "plain.json")
    plain.write_text(json.dumps(edit_with_reference()), encoding="utf-8")
    _, data = post_json(
        workbench.base, "/generate/import", {"path": str(plain), "scope": "project"}
    )
    body = {"workflow": ref, "images": [one["id"]], "instruction": "red", "written": WRITTEN}
    for change in (
        {"images": [one["id"], two["id"]]},
        {"variant": True},
        {"workflow": data["imported"]["ref"]},
    ):
        status, said = post_json(
            workbench.base, "/renders", {"kind": "edit", "body": {**body, **change}}
        )
        assert (status, said["code"]) == (400, "render.written_unfit"), change
