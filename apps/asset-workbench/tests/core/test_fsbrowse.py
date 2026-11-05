import pytest

from asset_workbench.features.core import fsbrowse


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


def test_browse_marks_a_folder_the_workbench_has_worked_in(tmp_path):
    (tmp_path / "plain").mkdir()
    (tmp_path / "made" / ".asset-workbench").mkdir(parents=True)

    result = fsbrowse.browse(str(tmp_path))

    assert {e["name"]: e["project"] for e in result["entries"]} == {"made": True, "plain": False}
