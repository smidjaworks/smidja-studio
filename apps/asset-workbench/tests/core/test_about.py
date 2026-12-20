"""Settings › about (desktop look canvas 2026-12-04, A2): GET /about answers what a bug report
needs, read from this computer, and POST /about/open shows the data or the log folder."""

from __future__ import annotations

import platform
from pathlib import Path

from conftest import get_json, post_json

from asset_workbench.services import about, updates


def test_about_answers_the_version_python_folders_and_what_it_talks_to(workbench):
    home = Path(get_json(workbench.base, "/about")["home"])
    assert get_json(workbench.base, "/about")["logs"]["bytes"] is None
    (home / "logs").mkdir()
    (home / "logs" / "desktop.log").write_text("x" * 10, encoding="utf-8")
    found = get_json(workbench.base, "/about")

    assert found["version"] == updates.current_version()
    assert found["install"] in ("setup", "source", "package")
    assert found["python"]["version"] == platform.python_version()
    assert found["python"]["embedded"] is (found["install"] == "setup")
    assert found["platform"] == platform.platform()
    assert found["server"]["address"] == workbench.root + "/"
    assert found["server"]["uptime_seconds"] >= 0
    assert found["comfy"]["url"] == "http://fake:8188"
    assert found["comfy"]["name"]
    assert found["llm"]["provider"] == "local"
    assert found["llm"]["model"] == "stub-model"
    assert found["logs"] == {"path": str(home / "logs"), "bytes": 10}
    assert found["catalog"]["path"].endswith("catalog.sqlite3")


def test_the_comfy_url_in_a_bug_report_carries_no_credentials():
    assert about.shareable_url("http://me:secret@box:8188/api?token=abc#x") == "http://box:8188/api"
    assert about.shareable_url("http://127.0.0.1:8188") == "http://127.0.0.1:8188"


def test_thecatalog_size_counts_its_write_ahead_log(tmp_path):
    catalog = tmp_path / "catalog.sqlite3"
    assert about.catalog_size(catalog) is None
    catalog.write_bytes(b"1234")
    (tmp_path / "catalog.sqlite3-wal").write_bytes(b"56")
    assert about.catalog_size(catalog) == 6


def test_a_git_file_that_is_not_text_reads_as_no_checkout(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "HEAD").write_bytes(bytes([0xFF, 0xFE, 0x00]))
    assert about.git_ref(tmp_path) is None


def test_a_folder_not_there_has_no_size(tmp_path):
    assert about.size_of(tmp_path / "nothing") is None
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "one.log").write_bytes(b"123")
    (tmp_path / "a" / "deeper").mkdir()
    (tmp_path / "a" / "deeper" / "two.log").write_bytes(b"45")
    assert about.size_of(tmp_path / "a") == 5
    assert about.size_of(tmp_path / "a" / "one.log") == 3


def test_the_git_ref_is_read_from_the_checkout_files(tmp_path):
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/desktop-app\n", encoding="utf-8")
    (git / "refs" / "heads" / "desktop-app").write_text("1a2b3c4d5e6f\n", encoding="utf-8")
    assert about.git_ref(tmp_path) == "desktop-app 1a2b3c4d"

    # A packed ref, and a worktree whose .git is a file naming its folder.
    (git / "refs" / "heads" / "desktop-app").unlink()
    (git / "packed-refs").write_text(
        "# pack\nabcdef0123 refs/heads/desktop-app\n", encoding="utf-8"
    )
    worktree = tmp_path / "tree"
    (git / "worktrees" / "tree").mkdir(parents=True)
    (git / "worktrees" / "tree" / "HEAD").write_text(
        "ref: refs/heads/desktop-app\n", encoding="utf-8"
    )
    (git / "worktrees" / "tree" / "commondir").write_text("../..\n", encoding="utf-8")
    worktree.mkdir()
    (worktree / ".git").write_text(f"gitdir: {git / 'worktrees' / 'tree'}\n", encoding="utf-8")
    assert about.git_ref(worktree) == "desktop-app abcdef01"

    (git / "HEAD").write_text("0123456789abcdef\n", encoding="utf-8")
    assert about.git_ref(tmp_path) == "01234567"
    assert about.git_ref(None) is None
    assert about.git_ref(tmp_path / "not-a-checkout") is None


def test_open_shows_the_named_folder_and_nothing_else(workbench, monkeypatch):
    shown: list[Path] = []
    monkeypatch.setattr(about, "open_folder", shown.append)
    home = Path(get_json(workbench.base, "/about")["home"])

    assert post_json(workbench.base, "/about/open", {"folder": "logs"}) == (200, {"ok": True})
    assert post_json(workbench.base, "/about/open", {"folder": "home"}) == (200, {"ok": True})
    assert shown == [home / "logs", home]

    status, answer = post_json(workbench.base, "/about/open", {"folder": "C:/Windows"})
    assert status == 400, answer
    assert shown == [home / "logs", home]
