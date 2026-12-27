"""Files carried to new places, all or none (services/carried.py): renamed on one drive, copied to
another with the originals deleted last, and put back when a step or the caller's work fails."""

from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from asset_workbench.services.carried import carried


@pytest.fixture
def moves(tmp_path) -> list[tuple[Path, Path]]:
    old, new = tmp_path / "old", tmp_path / "new"
    for name in ("frames", "out"):
        (old / name / "walk").mkdir(parents=True)
        (old / name / "walk" / "a.txt").write_text(name, encoding="utf-8")
    (old / "notes.txt").write_text("notes", encoding="utf-8")
    return [(old / n, new / n) for n in ("frames", "out", "notes.txt")]


def _files(folder: Path) -> set[str]:
    return {f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file()}


ALL = {"frames/walk/a.txt", "out/walk/a.txt", "notes.txt"}


def _another_drive(monkeypatch) -> None:
    def refused(source, target):
        raise OSError(errno.EXDEV, "not on this drive", str(source))

    monkeypatch.setattr(os, "rename", refused)


@pytest.mark.parametrize("other_drive", [False, True])
def test_everything_moves_once_the_work_is_done(tmp_path, monkeypatch, moves, other_drive):
    if other_drive:
        _another_drive(monkeypatch)

    with carried(moves):
        assert _files(tmp_path / "new") == ALL
        # Another drive's originals stay until the work is done.
        assert _files(tmp_path / "old") == (ALL if other_drive else set())

    assert (_files(tmp_path / "old"), _files(tmp_path / "new")) == (set(), ALL)


@pytest.mark.parametrize("other_drive", [False, True])
def test_everything_is_back_when_the_work_fails(tmp_path, monkeypatch, moves, other_drive):
    if other_drive:
        _another_drive(monkeypatch)

    with pytest.raises(RuntimeError), carried(moves):
        raise RuntimeError("the list could not be written")

    assert (_files(tmp_path / "old"), _files(tmp_path / "new")) == (ALL, set())


def test_a_refused_rename_is_never_copied_and_the_rest_goes_back(tmp_path, monkeypatch, moves):
    rename = os.rename

    def one_refused(source, target):
        if Path(source).name == "out":
            raise PermissionError(errno.EACCES, "open in another program", str(source))
        return rename(source, target)

    monkeypatch.setattr(os, "rename", one_refused)

    with pytest.raises(PermissionError), carried(moves):
        pytest.fail("nothing runs inside a move that was refused")

    assert (_files(tmp_path / "old"), _files(tmp_path / "new")) == (ALL, set())


def test_a_copy_never_lands_on_what_is_there(tmp_path, monkeypatch, moves):
    _another_drive(monkeypatch)
    (tmp_path / "new" / "out").mkdir(parents=True)
    (tmp_path / "new" / "out" / "theirs.txt").write_text("theirs", encoding="utf-8")

    with pytest.raises(FileExistsError), carried(moves):
        pytest.fail("nothing runs inside a move that was refused")

    assert _files(tmp_path / "old") == ALL
    assert _files(tmp_path / "new") == {"out/theirs.txt"}
