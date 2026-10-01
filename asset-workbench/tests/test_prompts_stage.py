import json

import pytest
from conftest import FakeCompleter

from asset_workbench.prompts_stage import PromptsStage


def test_generate_fills_the_batch_from_the_completer(tmp_path):
    stage = PromptsStage(tmp_path)
    payload = stage.generate(
        FakeCompleter(),
        anchor="a deer",
        idea=None,
        count=8,
        target_model="qwen",
        axes=[],
        model="stub",
        base_url="http://x/v1",
        temperature=0.9,
    )
    assert payload["count"] == 8
    assert stage.prompts[0]["prompt"] == "a sprite variation 1"


def test_editing_replaces_and_reindexes(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one"}, {"label": "B", "prompt": "two"}])
    assert [p["index"] for p in stage.prompts] == [0, 1]
    assert stage.prompts[1]["prompt"] == "two"


def test_save_writes_prompts_json_and_reloads(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "A", "prompt": "one", "axes": ["size and age"]}])
    output = stage.save()

    assert output == tmp_path / "prompts.json"
    on_disk = json.loads(output.read_text(encoding="utf-8"))
    assert on_disk["prompts"][0]["prompt"] == "one"

    # A fresh stage on the same folder resumes from the file.
    resumed = PromptsStage(tmp_path)
    assert resumed.count == 1
    assert resumed.prompts[0]["prompt"] == "one"


def test_saving_nothing_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no prompts"):
        PromptsStage(tmp_path).save()
