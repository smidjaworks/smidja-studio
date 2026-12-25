from __future__ import annotations

import threading

from asset_workbench import sources
from asset_workbench.projectdir import STATE, project_file, state_file
from asset_workbench.studio import Studio


def test_a_reopened_project_keeps_its_pipeline(tmp_path):
    state_file(tmp_path, "pipeline.json").parent.mkdir()
    state_file(tmp_path, "pipeline.json").write_text(
        '{"pipeline": "starter:x.json"}', encoding="utf-8"
    )

    studio = Studio(tmp_path)

    assert studio.pipeline == "starter:x.json"


def test_state_files_loose_in_the_project_are_not_read(tmp_path):
    # Projects from before .asset-workbench/ kept these loose; nothing moves them in any more.
    (tmp_path / "pipeline.json").write_text('{"pipeline": "starter:x.json"}', encoding="utf-8")

    studio = Studio(tmp_path)

    assert studio.pipeline is None
    assert (tmp_path / "pipeline.json").is_file()
    assert not state_file(tmp_path, "pipeline.json").exists()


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


def test_footage_folders_added_at_once_are_all_kept(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    folders = [tmp_path / f"clip{n}" for n in range(12)]
    for folder in folders:
        folder.mkdir()
    threads = [threading.Thread(target=sources.add, args=(game, f)) for f in folders]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert {r["label"] for r in sources.load(game)} == {f.name for f in folders}
