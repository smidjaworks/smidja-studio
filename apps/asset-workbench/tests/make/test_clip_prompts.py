"""POST /prompts/from-sources: one clip prompt per chosen render, written from the prompt that
made its picture, each row keeping the render it starts from."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from conftest import MediaComfyClient, get_json, post_json, render

from asset_workbench.features.make.routes import prompts as prompt_routes


def _renders(workbench, count=3):
    return [image["id"] for image in render(workbench, count, save=False)]


def test_each_chosen_render_becomes_a_clip_prompt_after_the_batch_named_after_its_picture(
    workbench,
):
    ids = _renders(workbench)
    batch = get_json(workbench.base, "/prompts.json")["prompts"]

    status, data = post_json(
        workbench.base,
        "/prompts/from-sources",
        {"render_ids": [ids[2], ids[0]], "note": "she turns", "existing": batch},
    )

    assert status == 200, data
    assert data["added"] == 2 and data["count"] == len(batch) + 2
    clips = data["prompts"][len(batch) :]
    assert [c["label"] for c in clips] == ["V3 · clip", "V1 · clip"]
    assert [c["source"] for c in clips] == [
        {"render_id": ids[2], "prompt": "a sprite variation 3"},
        {"render_id": ids[0], "prompt": "a sprite variation 1"},
    ]
    assert all("source" not in p for p in data["prompts"][: len(batch)])


def test_without_existing_prompts_the_clip_prompts_replace_the_batch(workbench):
    ids = _renders(workbench)

    _, data = post_json(workbench.base, "/prompts/from-sources", {"render_ids": [ids[1]]})

    assert data["count"] == 1 and data["prompts"][0]["source"]["render_id"] == ids[1]


def test_the_picture_a_clip_prompt_starts_from_is_saved_with_the_batch(workbench):
    ids = _renders(workbench)
    post_json(workbench.base, "/prompts/from-sources", {"render_ids": [ids[0]]})
    post_json(workbench.base, "/prompts/save", {})

    post_json(
        workbench.base,
        "/prompts/edit",
        {"prompts": get_json(workbench.base, "/prompts.json")["prompts"]},
    )

    assert get_json(workbench.base, "/prompts.json")["prompts"][0]["source"]["render_id"] == ids[0]


def test_a_clip_cannot_be_a_starting_picture_and_nothing_is_written(workbench):
    pictures = _renders(workbench, count=1)
    workbench.fakes.comfy = MediaComfyClient
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    clip = made["images"][-1]["id"]
    before = get_json(workbench.base, "/prompts.json")["prompts"]

    status, data = post_json(
        workbench.base, "/prompts/from-sources", {"render_ids": [pictures[0], clip]}
    )

    assert status == 400 and "not a picture" in data["message"]
    assert get_json(workbench.base, "/prompts.json")["prompts"] == before


@pytest.mark.parametrize(
    "render_ids, expected",
    [
        (["nope"], 404),  # a render that is not held
        ([], 400),  # choosing no render
    ],
)
def test_a_render_that_is_not_held_is_not_found_and_choosing_none_is_refused(
    workbench, render_ids, expected
):
    _renders(workbench, count=1)

    status, _ = post_json(workbench.base, "/prompts/from-sources", {"render_ids": render_ids})

    assert status == expected


# The describe-first path, driven directly: a held render with no prompt is rare (the app's own
# renders always have one), so it is set up here rather than through a server.


def _now(run, name):
    """The describe's turn on the render line, taken at once: there is no line here."""
    return run(None, None)


class _Job:
    def __init__(self):
        self.states = []

    def __call__(self, at, **fields):
        self.states.append(fields.get("label"))


def test_a_picture_with_a_prompt_is_not_described(tmp_path):
    image = {"prompt": "a fox girl", "file": str(tmp_path / "x.png")}

    assert (
        prompt_routes._still_prompt(image, None, None, None, None, _Job(), 0, _now) == "a fox girl"
    )


def test_a_picture_without_a_prompt_is_described_first(tmp_path, monkeypatch):
    file = tmp_path / "x.png"
    file.write_bytes(b"png")
    asked = {}

    def describe(client, graph, data, filename, question, **kw):
        asked.update(data=data, question=question, shape=kw["shape"])
        return {"items": [{"label": "description", "text": "a fox girl with a lantern"}]}

    monkeypatch.setattr(
        prompt_routes, "describe_pipeline", lambda *a: ({"name": "qwen3vl"}, {"g": 1})
    )
    job = _Job()

    text = prompt_routes._still_prompt(
        {"prompt": "", "file": str(file)},
        SimpleNamespace(describe=describe),
        SimpleNamespace(client=lambda: None),
        None,
        None,
        job,
        0,
        _now,
    )

    assert text == "a fox girl with a lantern"
    assert asked["data"] == b"png" and asked["shape"] == "free"
    assert job.states == ["describing the picture"]


def test_a_picture_without_a_prompt_and_no_describe_pipeline_is_refused_by_name(
    tmp_path, monkeypatch
):
    def none(*a):
        raise ValueError("no describe pipeline is set up")

    monkeypatch.setattr(prompt_routes, "describe_pipeline", none)

    with pytest.raises(
        ValueError, match="has no prompt, and it cannot be described: no describe pipeline"
    ):
        prompt_routes._still_prompt(
            {"prompt": "", "file": str(tmp_path / "x.png")}, None, None, None, None, _Job(), 0, _now
        )


def test_an_edited_base_is_what_the_clip_is_written_from_and_what_its_row_keeps(workbench):
    ids = _renders(workbench)
    asked = []

    class Recording:
        def complete(self, messages):
            from conftest import CANNED_VARIATIONS

            asked.append(messages[-1]["content"])
            return CANNED_VARIATIONS

    workbench.fakes.llm = Recording

    _, data = post_json(
        workbench.base,
        "/prompts/from-sources",
        {"render_ids": [ids[0], ids[1]], "bases": {ids[0]: "a fox girl, red cloak, side view"}},
    )

    assert "a fox girl, red cloak, side view" in asked[0] and "a sprite variation 2" in asked[1]
    assert data["prompts"][0]["source"]["prompt"] == "a fox girl, red cloak, side view"
    # Still named after the picture's own prompt.
    assert data["prompts"][0]["label"] == "V1 · clip"


def test_a_blank_base_falls_back_to_the_picture_s_own_prompt(workbench):
    ids = _renders(workbench)

    _, data = post_json(
        workbench.base, "/prompts/from-sources", {"render_ids": [ids[0]], "bases": {ids[0]: "  "}}
    )

    assert data["prompts"][0]["source"]["prompt"] == "a sprite variation 1"


def test_a_base_too_long_or_for_a_render_not_chosen_is_refused(workbench):
    ids = _renders(workbench)

    too_long, data = post_json(
        workbench.base,
        "/prompts/from-sources",
        {"render_ids": [ids[0]], "bases": {ids[0]: "x" * 5000}},
    )
    stray, other = post_json(
        workbench.base,
        "/prompts/from-sources",
        {"render_ids": [ids[0]], "bases": {ids[1]: "a fox"}},
    )

    assert too_long == 400 and "longer than" in data["message"]
    assert stray == 400 and "not chosen" in other["message"]


def _kept(workbench, name="fox-run.png"):
    import base64

    from conftest import PNG_1x1

    status, kept = post_json(
        workbench.base,
        "/generate/sources/keep",
        {"upload": {"name": name, "data": base64.b64encode(PNG_1x1).decode()}},
    )
    assert status == 200, kept
    return kept


def test_a_kept_picture_from_disk_is_written_from_its_base_and_the_row_keeps_its_name(workbench):
    kept = _kept(workbench)

    status, data = post_json(
        workbench.base,
        "/prompts/from-sources",
        {
            "render_ids": [kept["id"]],
            "bases": {kept["id"]: "a fox girl in a red cloak"},
            "labels": {kept["id"]: "fox-run.png"},
        },
    )

    assert status == 200, data
    assert data["prompts"][0]["source"] == {
        "render_id": kept["id"],
        "prompt": "a fox girl in a red cloak",
        "label": "fox-run.png",
    }
    post_json(workbench.base, "/prompts/save", {})
    assert (
        get_json(workbench.base, "/prompts.json")["prompts"][0]["source"]["label"] == "fox-run.png"
    )


def test_a_kept_picture_no_longer_stored_is_not_found(workbench):
    status, data = post_json(
        workbench.base,
        "/prompts/from-sources",
        {"render_ids": ["ref:000000000000.png"], "bases": {"ref:000000000000.png": "a fox"}},
    )

    assert status == 404 and "no longer stored" in data["message"]
