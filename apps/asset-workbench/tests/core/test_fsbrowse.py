import re
import urllib.parse

import pytest
from conftest import get_answer

from asset_workbench.features.core import fsbrowse
from asset_workbench.features.core.routes.browse import FILES_BY_PICK
from asset_workbench.ui.pagebuild import STATIC


def test_browse_lists_only_subdirectories_by_default(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "note.txt").write_text("x", encoding="utf-8")
    (tmp_path / "flow.json").write_text("{}", encoding="utf-8")

    result = fsbrowse.browse(str(tmp_path))

    kinds = {e["name"]: e["kind"] for e in result["entries"]}
    assert kinds == {"sub": "dir"}
    assert result["path"] == str(tmp_path.resolve())
    assert result["parent"] == str(tmp_path.resolve().parent)


def test_browse_includes_files_matching_the_suffix_filter(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "flow.json").write_text("{}", encoding="utf-8")
    (tmp_path / "note.txt").write_text("x", encoding="utf-8")

    result = fsbrowse.browse(str(tmp_path), files=(".json",))

    names = {e["name"]: e["kind"] for e in result["entries"]}
    assert names == {"sub": "dir", "flow.json": "file"}
    # Folders sort before files.
    assert result["entries"][0]["name"] == "sub"


def test_browse_of_a_missing_directory_is_a_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="no such directory"):
        fsbrowse.browse(str(tmp_path / "ghost"))


def test_the_route_browses_what_it_is_asked_to_pick_and_refuses_a_pick_it_does_not_know(
    workbench, tmp_path
):
    folder = tmp_path / "pipelines"
    (folder / "sub").mkdir(parents=True)
    (folder / "flow.json").write_text("{}", encoding="utf-8")
    at = urllib.parse.quote(str(folder))

    status, found = get_answer(workbench.base, f"/browse?path={at}&pick=workflow")

    assert status == 200 and [e["name"] for e in found["entries"]] == ["sub", "flow.json"]
    status, refused = get_answer(workbench.base, f"/browse?path={at}&pick=song")
    assert (status, refused["code"]) == (400, "browse.pick_unknown")


def test_browse_marks_a_folder_the_workbench_has_worked_in(tmp_path):
    (tmp_path / "plain").mkdir()
    (tmp_path / "made" / ".asset-workbench").mkdir(parents=True)

    result = fsbrowse.browse(str(tmp_path))

    assert {e["name"]: e["project"] for e in result["entries"]} == {"made": True, "plain": False}


def test_the_systems_window_offers_the_files_the_list_would():
    """The desktop window filters by endings the page gives it: the same ones `/browse` lists by."""
    page = (STATIC / "shared" / "folder_browser.tsx").read_text(encoding="utf-8")
    said = {
        pick: sorted(re.findall(r'"(\w+)"', files))
        for pick, files in re.findall(r"^  (\w+): \{ files: \[([^\]]*)\]", page, re.MULTILINE)
    }
    listed = {
        pick: sorted(suffix.removeprefix(".") for suffix in suffixes)
        for pick, suffixes in FILES_BY_PICK.items()
        if suffixes
    }
    assert said == listed
