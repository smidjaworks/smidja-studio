"""One contract for every adapter, and what each answers of its own. What asks no disk is asked
of both on any system; reading and replacing are the current system's."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from workbench_fs import (
    Posix,
    Windows,
    copy_atomic,
    current,
    for_name,
    read_text_shared,
    write_atomic,
    write_atomic_bytes,
)

BOTH = pytest.mark.parametrize("files", [Windows(), Posix()], ids=["windows", "posix"])


def test_the_current_file_system_is_the_one_this_runs_on():
    assert current().name == sys.platform
    assert [for_name(name).name for name in ("win32", "linux", "darwin")] == [
        "win32",
        "linux",
        "darwin",
    ]


# ---- comparing ---------------------------------------------------------------------------


@BOTH
def test_two_spellings_of_one_place_are_the_same(files, tmp_path):
    (tmp_path / "a").mkdir()
    assert files.same(tmp_path / "a", tmp_path / "a" / ".." / "a")
    assert not files.same(tmp_path / "a", tmp_path / "b")
    assert files.key(tmp_path / "a") == files.key(str(tmp_path / "a"))


def test_case_is_told_apart_on_linux_and_not_on_windows(tmp_path):
    assert Windows().same(tmp_path / "Hero", tmp_path / "hero")
    assert not Posix().same(tmp_path / "Hero", tmp_path / "hero")


@BOTH
def test_a_path_is_said_from_the_folder_it_is_in(files):
    path = PurePosixPath("/games/fox/a/b.png")
    assert files.relative(path, PurePosixPath("/games/fox")) == PurePosixPath("a/b.png")
    assert files.relative(path, path) == PurePosixPath()
    assert files.relative(path, PurePosixPath("/games/fo")) is None


def test_a_folder_in_another_case_holds_the_path_on_windows_only():
    path = PureWindowsPath("C:/Games/Fox/a.png")
    assert Windows().relative(path, PureWindowsPath("c:/games/fox")) == PurePosixPath("a.png")
    assert Posix().relative(path, PureWindowsPath("c:/games/fox")) is None


# ---- typed -------------------------------------------------------------------------------


@BOTH
@pytest.mark.parametrize("said", ["  /games/fox ", '"/games/fox"', "'/games/fox'"])
def test_spaces_and_quotes_round_a_typed_path_are_dropped(files, said):
    assert files.typed(said, {}) == Path("/games/fox")


@BOTH
def test_a_quoted_path_keeps_its_own_spaces_and_an_empty_one_is_here(files):
    assert files.typed('"/games/my fox "', {}) == Path("/games/my fox ")
    assert files.typed("  ", {}) == Path()


def test_a_tilde_is_the_persons_own_folder():
    assert Windows().typed("~/games", {"USERPROFILE": "C:/me"}) == Path("C:/me/games")
    assert Posix().typed("~/games", {"HOME": "/home/me"}) == Path("/home/me/games")
    assert Posix().typed("~", {"HOME": "/home/me"}) == Path("/home/me")
    assert Posix().typed("~fox/games", {"HOME": "/home/me"}) == Path("~fox/games")


def test_each_system_fills_in_its_own_variables_and_leaves_an_unknown_one():
    env = {"Art": "D:/art"}
    assert Windows().typed("%ART%/fox", env) == Path("D:/art/fox")
    assert Windows().typed("%NONE%/$Art", env) == Path("%NONE%/$Art")
    assert Posix().typed("$Art/fox", env) == Path("D:/art/fox")
    assert Posix().typed("${Art}/$NONE/%Art%", env) == Path("D:/art/$NONE/%Art%")


def test_a_file_address_is_the_path_it_names():
    assert Posix().typed("file:///home/me/my%20fox", {}) == Path("/home/me/my fox")
    assert Posix().typed("file://localhost/home/me", {}) == Path("/home/me")
    assert Windows().typed("file:///C:/my%20fox", {}) == Path("C:/my fox")
    assert Windows().typed("file://server/share/fox", {}) == Path("//server/share/fox")


# ---- written whole -----------------------------------------------------------------------


def test_a_file_is_written_whole_its_folder_made_and_no_temp_left(tmp_path):
    path = tmp_path / "nested" / "blob.bin"
    write_atomic_bytes(path, b"first")
    write_atomic_bytes(path, b"second")
    assert path.read_bytes() == b"second"
    assert [p.name for p in path.parent.iterdir()] == ["blob.bin"]


def test_windows_replaces_the_usual_way_where_there_is_no_posix_rename(tmp_path, monkeypatch):
    # FAT, or a Windows before 10 1709: _posix_replace says so rather than fail.
    monkeypatch.setattr("workbench_fs.windows._posix_replace", lambda temp, path: False)
    temp, path = tmp_path / "a.tmp", tmp_path / "a.txt"
    path.write_bytes(b"old")
    temp.write_bytes(b"new")
    Windows().replace(temp, path)
    assert path.read_bytes() == b"new"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def test_a_failed_write_leaves_the_file_and_no_temp(tmp_path, monkeypatch):
    path = tmp_path / "kept.txt"
    write_atomic(path, "kept")

    def refuse(self, temp, path):
        raise OSError("no")

    monkeypatch.setattr(type(current()), "replace", refuse)
    with pytest.raises(OSError, match="no"):
        write_atomic(path, "lost")
    assert path.read_text(encoding="utf-8") == "kept"
    assert [p.name for p in tmp_path.iterdir()] == ["kept.txt"]


def test_a_copy_keeps_the_times_and_takes_the_place_of_what_was_there(tmp_path):
    source, target = tmp_path / "a.png", tmp_path / "out" / "a.png"
    source.write_bytes(b"new")
    os.utime(source, (1_000_000_000, 1_000_000_000))
    write_atomic_bytes(target, b"old")
    copy_atomic(source, target)
    assert target.read_bytes() == b"new"
    assert int(target.stat().st_mtime) == 1_000_000_000
    assert [p.name for p in target.parent.iterdir()] == ["a.png"]


def test_text_is_read_with_or_without_a_bom(tmp_path):
    path = tmp_path / "a.txt"
    path.write_bytes("kůň".encode("utf-8-sig"))
    assert read_text_shared(path) == "kůň"
    write_atomic(path, "a\r\nb\n")
    assert read_text_shared(path) == "a\r\nb\n"


def test_a_file_missing_says_so(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_text_shared(tmp_path / "none.txt")


def test_readers_and_writers_of_one_file_never_refuse_each_other(tmp_path):
    path = tmp_path / "busy.txt"
    write_atomic(path, "0")
    done = threading.Event()
    failures: list[str] = []

    def read() -> None:
        while not done.is_set():
            try:
                assert read_text_shared(path).strip("x").isdigit()
            except Exception as error:  # noqa: BLE001 -- any failure is the finding
                failures.append(repr(error))

    readers = [threading.Thread(target=read) for _ in range(3)]
    for reader in readers:
        reader.start()
    try:
        for n in range(100):
            write_atomic(path, f"{n}" + "x" * 2000)
    finally:
        done.set()
        for reader in readers:
            reader.join()
    assert failures == []
    assert [p.name for p in tmp_path.iterdir()] == ["busy.txt"]
