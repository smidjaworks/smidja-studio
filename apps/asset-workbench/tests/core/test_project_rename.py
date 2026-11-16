"""Renaming a game: the name on its tab and in lists changes, its folder does not."""

from __future__ import annotations

from conftest import get_json, post_json


def test_a_game_is_renamed_and_its_folder_stays(bare_workbench, tmp_path):
    folder = tmp_path / "meadow"
    folder.mkdir()
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})[1]

    status, renamed = post_json(
        bare_workbench.base, "/projects/rename", {"id": entry["id"], "label": "  Snow   Fox  "}
    )

    assert status == 200, renamed
    assert renamed["label"] == "Snow Fox" and renamed["path"] == entry["path"]
    (listed,) = get_json(bare_workbench.base, "/projects.json")["entries"]
    assert listed["label"] == "Snow Fox" and listed["id"] == entry["id"]
    assert folder.is_dir() and not (tmp_path / "Snow Fox").exists()


def test_an_empty_or_long_name_and_an_unknown_game_are_refused(bare_workbench, tmp_path):
    folder = tmp_path / "meadow"
    folder.mkdir()
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})[1]

    def rename(entry_id: str, label: str) -> tuple[int, str]:
        status, answer = post_json(
            bare_workbench.base, "/projects/rename", {"id": entry_id, "label": label}
        )
        return status, answer.get("code")

    assert rename(entry["id"], "   ") == (400, "project.bad_label")
    assert rename(entry["id"], "x" * 81) == (400, "project.bad_label")
    assert rename("nope", "Fox") == (404, "project.missing")
    assert get_json(bare_workbench.base, "/projects.json")["entries"][0]["label"] == "meadow"
