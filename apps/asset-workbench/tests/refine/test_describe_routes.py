"""Describing a picture: the page sends one, the server runs it through a Generate
Text workflow in ComfyUI and hands back the characteristics."""

import base64
import json
import urllib.error

import pytest
from conftest import SRC, FakeComfyClient, PNG_1x1, capture_comfy, get_bytes, get_json, post_json


def _upload(name="fox.png"):
    return {"name": name, "data": base64.b64encode(PNG_1x1).decode()}


def _ask(workbench, **fields):
    return post_json(
        workbench.base,
        "/prompts/describe",
        {"upload": _upload(), "question": "what style is it?", **fields},
    )


def test_the_bundled_starter_is_offered_as_the_describe_pipeline(workbench):
    state = get_json(workbench.base, "/describe.json")

    assert [w["ref"] for w in state["workflows"]] == ["starter:describe-qwen3vl.json"]
    assert state["workflow"] == "starter:describe-qwen3vl.json" and state["saved"] is None
    assert [p["id"] for p in state["presets"]][:2] == ["all", "style"]


def test_the_bundled_starter_has_thinking_on_because_the_model_answers_nothing_without_it():
    # Qwen3-VL on ComfyUI 0.38 returned an empty answer for most questions with it off.
    starter = SRC / "starters" / "describe-qwen3vl.json"
    graph = json.loads(starter.read_text(encoding="utf-8"))

    texts = [n for n in graph.values() if n["class_type"] == "TextGenerate"]
    assert [n["inputs"]["thinking"] for n in texts] == [True]


def test_text_pipelines_are_called_text_and_left_out_of_the_render_choices_by_type(workbench):
    workflows = get_json(workbench.base, "/generate/workflows")["workflows"]

    kinds = {w["ref"]: w["type"] for w in workflows}
    assert kinds["starter:describe-qwen3vl.json"] == "text" and kinds["global:flux.json"] == "image"


def test_a_dropped_file_is_uploaded_described_and_split_into_characteristics(workbench):
    clients = capture_comfy(workbench)
    status, data = _ask(workbench, shape="labelled", detail="short", temperature=0.2)

    assert status == 200, data
    assert [(i["label"], i["target"]) for i in data["items"]] == [
        ("subject", "anchor"),
        ("style", "rules"),
        ("palette", "rules"),
    ]
    assert data["prose"] is False and data["workflow"] == "starter:describe-qwen3vl.json"
    client = clients[-1]
    assert (
        client.uploads[0][0] == "asset-workbench-describe.png" and client.uploads[0][1] == PNG_1x1
    )
    graph = client.graphs[-1]
    assert graph["8"]["inputs"]["image"] == "asset-workbench-describe.png"
    assert graph["6"]["inputs"]["prompt"] == data["instruction"]
    assert graph["6"]["inputs"]["prompt"].startswith("what style is it?")
    assert (
        graph["6"]["inputs"]["max_length"] == 160
        and graph["6"]["inputs"]["sampling_mode.temperature"] == 0.2
    )


def test_describing_is_recorded_in_the_activity_log(workbench):
    _ask(workbench)

    events = get_json(workbench.base, "/events.json")["events"]
    assert events[0]["kind"] == "described" and events[0]["count"] == 3


def test_a_render_held_in_the_project_can_be_the_picture(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    render = made["images"][0]["id"]

    status, data = post_json(
        workbench.base, "/prompts/describe", {"render_id": render, "question": "what is it?"}
    )

    assert status == 200 and len(data["items"]) == 3


def test_a_free_form_answer_is_flagged_as_prose(workbench):
    workbench.fakes.comfy = type(
        "Prose", (FakeComfyClient,), {"answer": "A fox girl in pixel art."}
    )
    status, data = _ask(workbench, shape="free")

    assert status == 200 and data["prose"] is True and data["items"][0]["label"] == "description"


def test_no_picture_or_two_pictures_is_refused(workbench):
    status, data = post_json(workbench.base, "/prompts/describe", {"question": "x"})
    assert status == 400 and "choose one image" in data["message"]

    status, data = _ask(workbench, render_id="abc")
    assert status == 400 and "choose one image" in data["message"]


def test_an_unknown_render_and_an_unreadable_file_are_refused(workbench):
    status, data = post_json(
        workbench.base, "/prompts/describe", {"render_id": "nope", "question": "x"}
    )
    assert status == 404

    status, data = post_json(
        workbench.base,
        "/prompts/describe",
        {"upload": {"name": "a.png", "data": "***"}, "question": "x"},
    )
    assert status == 400 and "could not be read" in data["message"]


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"question": "  "}, "write what"),
        ({"detail": "huge"}, "detail must be"),
        ({"temperature": 5}, "temperature"),
        ({"shape": "loud"}, "shape must be"),
    ],
)
def test_an_empty_question_and_bad_knobs_are_refused_before_comfyui_is_asked(
    workbench, fields, message
):
    status, data = _ask(workbench, **fields)
    assert status == 400 and message in data["message"]


def test_a_saved_pipeline_that_is_gone_says_no_pipeline_is_set_up(workbench):
    post_json(workbench.base, "/settings", {"describe_workflow": "global:missing.json"})

    status, data = _ask(workbench)

    assert status == 400 and "no describe pipeline" in data["message"]


def _second_pipeline(workbench, tmp_path, name="describe-copy.json"):
    """A copy of the starter imported into the project, which lists ahead of the starter."""
    path = tmp_path / name
    path.write_text((SRC / "starters/describe-qwen3vl.json").read_text(), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    return f"project:{name}"


def test_a_pipeline_named_in_the_request_wins_over_the_saved_one_and_the_first_found(
    workbench, tmp_path
):
    copy = _second_pipeline(workbench, tmp_path)
    assert get_json(workbench.base, "/describe.json")["workflow"] == copy
    post_json(workbench.base, "/settings", {"describe_workflow": copy})

    status, data = _ask(workbench, workflow="starter:describe-qwen3vl.json")

    assert status == 200 and data["workflow"] == "starter:describe-qwen3vl.json"
    assert (
        get_json(workbench.base, "/events.json")["events"][0]["workflow"]
        == "starter:describe-qwen3vl.json"
    )
    # ... and is the one the next describe starts from: the dialog's choice is the setting.
    assert (
        get_json(workbench.base, "/settings.json")["describe_workflow"]
        == "starter:describe-qwen3vl.json"
    )


def test_a_pipeline_named_in_the_request_that_is_gone_is_refused_by_name(workbench):
    status, data = _ask(workbench, workflow="project:gone.json")

    assert status == 400 and "project:gone.json" in data["message"]


def test_a_pipeline_without_a_picture_slot_is_refused_with_the_reason(workbench, tmp_path):
    graph = json.loads((SRC / "starters/describe-qwen3vl.json").read_text())
    del graph["8"]
    graph["6"]["inputs"]["image"] = None
    path = tmp_path / "noimage.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})

    status, data = _ask(workbench, workflow="project:noimage.json")

    assert status == 400 and "Load Image" in data["message"]


def test_a_comfyui_failure_comes_back_as_an_error_and_the_job_ends(workbench):
    workbench.fakes.comfy = lambda: FakeComfyClient(fail=(1,))
    status, data = _ask(workbench)

    assert status >= 400 and "out of memory" in data["message"]


def test_presets_can_be_saved_edited_and_deleted_over_http(workbench):
    status, data = post_json(
        workbench.base, "/describe/presets", {"name": "palette", "text": "list hex colours"}
    )
    assert status == 200
    mine = data["saved"]["id"]
    assert data["presets"][-1]["name"] == "palette"

    status, data = post_json(
        workbench.base, "/describe/presets", {"name": "palette 2", "text": "hex", "id": mine}
    )
    assert status == 200 and data["presets"][-1]["name"] == "palette 2"

    status, data = post_json(workbench.base, f"/describe/presets?id={mine}", {}, method="DELETE")
    assert status == 200 and all(p["builtin"] for p in data["presets"])
    status, _ = post_json(workbench.base, f"/describe/presets?id={mine}", {}, method="DELETE")
    assert status == 404


def test_the_describe_pipeline_can_be_chosen_in_settings(workbench):
    status, data = post_json(
        workbench.base, "/settings", {"describe_workflow": "starter:describe-qwen3vl.json"}
    )

    assert status == 200 and data["describe_workflow"] == "starter:describe-qwen3vl.json"
    assert get_json(workbench.base, "/describe.json")["saved"] == "starter:describe-qwen3vl.json"


# ---- the copy of the picture kept in the project ------------------------------------


def test_describing_keeps_one_copy_of_the_picture_in_the_project_and_names_it(workbench):
    status, data = _ask(workbench)

    assert status == 200 and data["reference"].startswith("references/")
    assert (workbench.project / data["reference"]).read_bytes() == PNG_1x1
    # The same picture again lands on the same file.
    assert _ask(workbench)[1]["reference"] == data["reference"]
    assert len(list((workbench.project / "references").iterdir())) == 1


def test_a_describe_that_fails_leaves_no_copy_behind(workbench):
    workbench.fakes.comfy = lambda: FakeComfyClient(fail=(1,))

    _ask(workbench)

    assert not (workbench.project / "references").exists()


def test_a_stored_picture_can_be_described_again_without_uploading_it(workbench):
    _, first = _ask(workbench)
    clients = capture_comfy(workbench)
    status, data = post_json(
        workbench.base,
        "/prompts/describe",
        {"reference": first["reference"], "question": "and the palette?"},
    )

    assert status == 200 and data["reference"] == first["reference"]
    assert clients[-1].uploads[0][1] == PNG_1x1


def test_a_stored_picture_is_one_picture_and_cannot_name_a_file_outside_its_folder(workbench):
    _, first = _ask(workbench)

    status, data = _ask(workbench, reference=first["reference"])
    assert status == 400 and "choose one image" in data["message"]

    for name in ("../prompts.json", "references/../x", "missing.png", r"..\x"):
        status, _ = post_json(
            workbench.base, "/prompts/describe", {"reference": name, "question": "x"}
        )
        assert status == 404, name


def test_the_stored_picture_and_its_thumbnail_are_served_and_a_missing_one_is_a_404(workbench):
    name = _ask(workbench)[1]["reference"].split("/")[1]

    body, kind = get_bytes(workbench.base, f"/prompts/reference/{name}")
    assert body == PNG_1x1 and kind == "image/png"
    _, kind = get_bytes(workbench.base, f"/prompts/reference/{name}/thumb?w=64")
    assert kind == "image/jpeg"
    with pytest.raises(urllib.error.HTTPError) as gone:
        get_bytes(workbench.base, "/prompts/reference/nope.png")
    assert gone.value.code == 404


def test_the_picture_a_batch_was_made_from_is_kept_in_prompts_json_and_comes_back(workbench):
    reference = _ask(workbench)[1]["reference"]
    image = {
        "file": reference,
        "name": "fox.png",
        "origin": "from disk",
        "question": "what style is it?",
        "shape": "labelled",
        "detail": "normal",
        "temperature": 0.7,
        "workflow": "starter:describe-qwen3vl.json",
    }

    post_json(
        workbench.base,
        "/prompts/edit",
        {"prompts": [{"label": "A", "prompt": "a fox"}], "image": image},
    )
    assert get_json(workbench.base, "/prompts.json")["request"]["image"] == image
    post_json(workbench.base, "/prompts/save", {})

    on_disk = json.loads(
        (workbench.project / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
    )
    assert on_disk["source"]["image"] == image and "image" not in on_disk["settings"]
    # An edit that says nothing about the picture leaves it; one that says null clears it.
    post_json(workbench.base, "/prompts/edit", {"prompts": [{"label": "A", "prompt": "a fox"}]})
    assert get_json(workbench.base, "/prompts.json")["request"]["image"] == image
    post_json(
        workbench.base,
        "/prompts/edit",
        {"prompts": [{"label": "A", "prompt": "a fox"}], "image": None},
    )
    assert get_json(workbench.base, "/prompts.json")["request"]["image"] is None
