import json

import pytest
from conftest import FakeCompleter

from asset_workbench.features.make.prompts_stage import PromptsStage
from asset_workbench.model_prompts import render


class _RecordingCompleter(FakeCompleter):
    def __init__(self):
        self.seen = None

    def complete(self, messages):
        self.seen = messages
        return super().complete(messages)


def _generate(stage, completer, **extra):
    return stage.generate(
        completer,
        anchor="a deer",
        idea=None,
        count=8,
        target_model="qwen",
        axes=[],
        model="stub",
        base_url="http://x/v1",
        temperature=0.9,
        **extra,
        prompts=render,
    )


def test_the_rules_reach_the_completer(tmp_path):
    completer = _RecordingCompleter()
    _generate(PromptsStage(tmp_path), completer, rules="no wings")

    assert "no wings" in completer.seen[1]["content"]


def test_the_anchor_and_rules_come_back_after_save_and_a_fresh_stage(tmp_path):
    stage = PromptsStage(tmp_path)
    _generate(stage, FakeCompleter(), rules="no wings")
    stage.save()

    on_disk = json.loads(
        (tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
    )
    assert on_disk["source"]["anchor"] == "a deer"
    assert "anchor" not in on_disk["settings"]  # it lives under source, not twice

    resumed = PromptsStage(tmp_path)
    assert resumed.request["anchor"] == "a deer"
    assert resumed.request["rules"] == "no wings"


def test_adding_keeps_the_existing_prompts_and_tells_the_writer_about_them(tmp_path):
    stage = PromptsStage(tmp_path)
    completer = _RecordingCompleter()
    existing = [{"label": "Old", "prompt": "an old prompt", "axes": []}]

    payload = _generate(stage, completer, existing=existing)

    assert "- an old prompt" in completer.seen[1]["content"]
    assert payload["added"] == 8 and payload["count"] == 9
    assert stage.prompts[0]["prompt"] == "an old prompt"
    assert [p["index"] for p in stage.prompts] == list(range(9))


def test_without_existing_prompts_the_batch_is_replaced(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "Old", "prompt": "an old prompt"}])

    payload = _generate(stage, FakeCompleter())

    assert payload["count"] == payload["added"] == 8
    assert stage.prompts[0]["prompt"] == "a sprite variation 1"
    assert all(p["prompt"] != "an old prompt" for p in stage.prompts)


def test_a_nudge_steers_one_call_but_is_not_kept_as_a_batch_rule(tmp_path):
    stage = PromptsStage(tmp_path)
    completer = _RecordingCompleter()

    _generate(stage, completer, rules="no wings", nudge="a calmer pose", existing=[])

    user = completer.seen[1]["content"]
    assert "no wings" in user and "a calmer pose" in user
    assert stage.request["rules"] == "no wings"


def test_editing_replaces_and_reindexes(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one"}, {"label": "B", "prompt": "two"}])
    assert [p["index"] for p in stage.prompts] == [0, 1]
    assert stage.prompts[1]["prompt"] == "two"


def test_save_writes_prompts_json_and_reloads(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one", "axes": ["size and age"]}])
    output = stage.save()

    assert output == tmp_path / ".asset-workbench" / "prompts.json"
    on_disk = json.loads(output.read_text(encoding="utf-8"))
    assert on_disk["prompts"][0]["prompt"] == "one"

    # A fresh stage on the same folder resumes from the file.
    resumed = PromptsStage(tmp_path)
    assert resumed.count == 1
    assert resumed.prompts[0]["prompt"] == "one"


def test_saving_nothing_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no prompts"):
        PromptsStage(tmp_path).save()


def test_a_prompt_of_your_own_is_marked_and_the_mark_survives_save_and_reload(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts(
        [
            {"label": "Mine 1", "prompt": "a deer with a lantern", "yours": True},
            {"label": "V1", "prompt": "a writer prompt"},
        ]
    )
    stage.save()

    on_disk = json.loads(
        (tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
    )
    assert on_disk["prompts"][0]["yours"] is True
    # The writer's prompts read exactly as they did before the mark existed.
    assert "yours" not in on_disk["prompts"][1]
    assert [p.get("yours", False) for p in PromptsStage(tmp_path).prompts] == [True, False]


def test_the_library_prompt_a_row_came_from_survives_save_and_reload(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts(
        [
            {"label": "From the library", "prompt": "a deer", "from_library": "ab12cd34"},
            {"label": "V1", "prompt": "a writer prompt"},
        ]
    )
    stage.save()

    on_disk = json.loads(
        (tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
    )
    assert on_disk["prompts"][0]["from_library"] == "ab12cd34"
    # Only written when set, so a batch from the writer reads exactly as before.
    assert "from_library" not in on_disk["prompts"][1]
    assert [p.get("from_library") for p in PromptsStage(tmp_path).prompts] == ["ab12cd34", None]


@pytest.mark.parametrize("junk", [None, "", 7, ["ab12cd34"], "x" * 9])
def test_a_stray_from_library_value_is_dropped(tmp_path, junk):
    stage = PromptsStage(tmp_path)

    stage.set_prompts([{"label": "A", "prompt": "a deer", "from_library": junk}])

    assert "from_library" not in stage.prompts[0]


def test_what_the_writer_writes_for_a_library_prompt_is_marked_as_its_variations(tmp_path):
    stage = PromptsStage(tmp_path)
    existing = [
        {"label": "From the library", "prompt": "a deer", "axes": [], "from_library": "ab12cd34"}
    ]

    _generate(stage, FakeCompleter(), existing=existing, parent="ab12cd34")

    kept, *written = stage.prompts
    assert kept["from_library"] == "ab12cd34" and written
    assert all(p["from_library"] == "ab12cd34" for p in written)
    _generate(stage, FakeCompleter(), existing=stage.prompts)  # no parent: nothing new is marked
    assert [p.get("from_library") for p in stage.prompts][len(written) + 1 :] == [None] * len(
        written
    )


def test_a_batch_made_only_of_your_own_prompts_saves_without_an_anchor(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "Mine 1", "prompt": "a deer", "yours": True}])

    stage.save()

    on_disk = json.loads(
        (tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
    )
    assert on_disk["source"] == {"anchor": None, "idea": None} and on_disk["count"] == 1


def test_adding_with_the_writer_keeps_your_prompts_marked_as_yours(tmp_path):
    stage = PromptsStage(tmp_path)
    existing = [{"label": "Mine 1", "prompt": "a deer with a lantern", "axes": [], "yours": True}]

    _generate(stage, _RecordingCompleter(), existing=existing)

    assert stage.prompts[0]["yours"] is True
    assert all("yours" not in p for p in stage.prompts[1:])


def test_only_a_true_yours_counts_so_a_stray_value_is_ignored(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one", "yours": "yes"}])
    assert "yours" not in stage.prompts[0]


_IMAGE = {
    "file": "references/ab12cd34ef56.png",
    "name": "fox.png",
    "origin": "renders · flux · Oct 9",
    "question": "what style?",
    "shape": "labelled",
    "detail": "normal",
    "temperature": 0.7,
    "workflow": "starter:describe-qwen3vl.json",
}


def test_the_picture_a_batch_was_made_from_survives_save_and_reload(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one"}], image=_IMAGE)
    stage.save()

    on_disk = json.loads(
        (tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
    )
    assert on_disk["source"]["image"] == _IMAGE
    assert PromptsStage(tmp_path).request["image"] == _IMAGE


def test_an_edit_that_sends_no_picture_keeps_it_and_one_that_sends_none_clears_it(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one"}], image=_IMAGE)

    stage.set_prompts([{"label": "A", "prompt": "two"}])
    assert stage.request["image"] == _IMAGE

    stage.set_prompts([{"label": "A", "prompt": "two"}], image=None)
    assert stage.request["image"] is None
    stage.save()
    assert (
        "image"
        not in json.loads(
            (tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8")
        )["source"]
    )


def test_a_new_batch_is_still_made_from_the_same_picture(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one"}], image=_IMAGE)

    _generate(stage, FakeCompleter())

    assert stage.request["image"] == _IMAGE


@pytest.mark.parametrize(
    "junk",
    [
        "references/x.png",
        {"file": "frames/other.png", "name": "x"},
        {"file": "references/../prompts.json"},
        {"name": "no file"},
        ["references/x.png"],
    ],
)
def test_a_picture_that_does_not_point_into_references_is_dropped(tmp_path, junk):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one"}], image=junk)
    assert stage.request["image"] is None


def test_a_picture_keeps_only_the_known_fields_of_the_right_type(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts(
        [{"label": "A", "prompt": "one"}],
        image={**_IMAGE, "temperature": "hot", "extra": 1, "shape": True},
    )

    assert stage.request["image"] == {
        k: v for k, v in _IMAGE.items() if k not in ("temperature", "shape")
    }


def test_a_broken_prompts_file_is_set_aside_before_the_first_edit_writes_over_it(tmp_path):
    file = tmp_path / ".asset-workbench" / "prompts.json"
    file.parent.mkdir()
    file.write_text("[", encoding="utf-8")

    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "deer", "prompt": "a deer"}])
    stage.keep()

    (aside,) = file.parent.glob("prompts.json.corrupt-*")
    assert aside.read_text(encoding="utf-8") == "["
    assert [p["prompt"] for p in PromptsStage(tmp_path).prompts] == ["a deer"]
