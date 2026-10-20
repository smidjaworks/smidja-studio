from __future__ import annotations

import json

from asset_workbench.projectdir import DIRNAME, STATE, adopt_legacy, project_file, readable, state_file
from asset_workbench.studio import Studio


def _loose(folder):
    (folder / "renders").mkdir(parents=True)
    (folder / "renders" / "images.json").write_text("[]", encoding="utf-8")
    (folder / "renders" / "recipe.json").write_text("{}", encoding="utf-8")
    for name in ("events.json", "waiting.json", "looks.json", "pipeline.json"):
        (folder / name).write_text("[]", encoding="utf-8")
    (folder / "prompts.json").write_text("{}", encoding="utf-8")


def test_loose_state_files_are_moved_into_the_hidden_folder_when_a_studio_opens(tmp_path):
    _loose(tmp_path)

    Studio(tmp_path)

    for name in ("prompts.json", "events.json", "looks.json", "pipeline.json", "images.json", "recipe.json"):
        assert state_file(tmp_path, name).is_file()
    # The old waiting list is moved in too, and then taken into the render line.
    assert state_file(tmp_path, "render_queue.json").is_file()
    assert not state_file(tmp_path, "waiting.json").exists()
    assert not (tmp_path / "events.json").exists()
    assert not (tmp_path / "renders" / "images.json").exists()


def test_a_file_already_in_the_hidden_folder_is_never_overwritten(tmp_path):
    _loose(tmp_path)
    state_file(tmp_path, "events.json").parent.mkdir()
    state_file(tmp_path, "events.json").write_text('["new"]', encoding="utf-8")

    moved = adopt_legacy(tmp_path)

    assert "events.json" not in moved
    assert json.loads(state_file(tmp_path, "events.json").read_text(encoding="utf-8")) == ["new"]
    assert (tmp_path / "events.json").is_file()


def test_a_project_with_nothing_loose_is_left_untouched(tmp_path):
    assert adopt_legacy(tmp_path) == []
    assert not (tmp_path / DIRNAME).exists()


def test_a_project_that_was_not_adopted_yet_is_still_readable(tmp_path):
    _loose(tmp_path)

    assert readable(tmp_path, "images.json") == tmp_path / "renders" / "images.json"
    assert readable(tmp_path, "events.json") == tmp_path / "events.json"
    assert readable(tmp_path, "nothing.json") == state_file(tmp_path, "nothing.json")


def test_a_reopened_project_keeps_its_renders_and_pipeline(tmp_path):
    _loose(tmp_path)
    (tmp_path / "pipeline.json").write_text('{"pipeline": "starter:x.json"}', encoding="utf-8")

    studio = Studio(tmp_path)

    assert studio.pipeline == "starter:x.json"


def test_every_state_file_round_trips_by_its_key(tmp_path):
    for key, spec in STATE.items():
        file = project_file(tmp_path, key)
        assert file.path == state_file(tmp_path, spec.name)
        assert file.read() == spec.kind()
        value = {"k": 1} if spec.kind is dict else [{"k": 1}]
        file.write(value)
        assert project_file(tmp_path, key).read() == value


def test_a_state_file_of_the_wrong_shape_is_set_aside_not_written_over(tmp_path):
    path = state_file(tmp_path, "looks.json")
    path.parent.mkdir()
    path.write_text("[1, 2]", encoding="utf-8")
    assert project_file(tmp_path, "looks").read() == {}
    assert not path.exists()
    assert list(path.parent.glob("looks.json.corrupt-*"))
