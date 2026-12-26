"""scripts/release.py, the release flow (CONTRIBUTING.md, Releasing): the version raised in
every project, the release notes read, the setup's checksum checked. Tag,
push and publish talk to GitHub and are not run here."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[4]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("release", REPO / "scripts" / "release.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["release"] = module
    spec.loader.exec_module(module)
    return module


release = _load()


def test_the_notes_are_the_file_handed_in(tmp_path: Path):
    notes = tmp_path / "notes.md"
    notes.write_text("\n### Added\n\n- A thing.\n\n", encoding="utf-8")
    assert release.read_notes(notes) == "### Added\n\n- A thing."


def test_missing_notes_are_refused(tmp_path: Path):
    with pytest.raises(release.Refused, match="no notes"):
        release.read_notes(tmp_path / "notes.md")


def test_empty_notes_are_refused(tmp_path: Path):
    notes = tmp_path / "notes.md"
    notes.write_text("  \n", encoding="utf-8")
    with pytest.raises(release.Refused, match="empty"):
        release.read_notes(notes)


def test_the_notes_say_how_to_install_the_unsigned_setup():
    notes = release.notes_text("- A bug.", "1.1.0")
    assert notes.startswith("- A bug.")
    assert "SmidjaStudio-Setup-1.1.0.exe" in notes and "Run anyway" in notes


def test_the_notes_say_where_the_source_of_the_gpl_parts_is():
    assert release.sources_name("1.1.0") in release.notes_text("- A bug.", "1.1.0")


def test_notes_github_would_refuse_are_refused():
    with pytest.raises(release.Refused, match="125,000"):
        release.notes_text("x" * 130_000, "1.1.0")


def test_versions_parse_and_an_older_one_is_refused():
    assert release.parse_version("1.2.3-rc.1") == (1, 2, 3, "rc.1")
    assert release.is_prerelease("1.2.3-rc.1") and not release.is_prerelease("1.2.3")
    release.check_newer("1.0.0", "1.0.0")
    with pytest.raises(release.Refused):
        release.check_newer("0.9.9", "1.0.0")
    with pytest.raises(release.Refused):
        release.parse_version("v1.0")


def _project(root: Path, where: str, version: str = "1.0.0") -> Path:
    path = root / where / "pyproject.toml"
    path.parent.mkdir(parents=True)
    path.write_text(f'[project]\nname = "x"\nversion = "{version}"\n\n[tool.x]\nversion = "9"\n')
    return path


def test_bump_moves_what_is_in_step_and_leaves_a_lib_with_its_own_version(tmp_path: Path):
    app = _project(tmp_path, "apps/asset-workbench")
    tool = _project(tmp_path, "tools/a")
    own = _project(tmp_path, "libs/b", version="2.1.0")
    programs = [tmp_path / path for path in release.GO_VERSIONS]
    for go in programs:
        go.parent.mkdir(parents=True)
        go.write_text('package main\n\nconst Version = "1.0.0"\n')
    assert set(release.bump(tmp_path, "1.1.0", "1.0.0")) == {app, tool, *programs}
    for path in (app, tool):
        assert 'version = "1.1.0"' in path.read_text() and 'version = "9"' in path.read_text()
    assert 'version = "2.1.0"' in own.read_text()
    for go in programs:
        assert 'const Version = "1.1.0"' in go.read_text()


def test_a_project_without_a_version_is_refused_not_skipped(tmp_path: Path):
    (tmp_path / "tools" / "a").mkdir(parents=True)
    (tmp_path / "tools" / "a" / "pyproject.toml").write_text('[project]\nname = "x"\n')
    with pytest.raises(release.Refused, match="no version"):
        release.bump(tmp_path, "1.1.0", "1.0.0")


LOCK = """version = 1

[[package]]
name = "numpy"
version = "1.0.0"
source = { registry = "https://pypi.org/simple" }

[[package]]
name = "sprite-packer"
version = "1.0.0"
source = { editable = "." }

[[package]]
name = "workbench-llm"
version = "1.0.0"
source = { directory = "../../libs/workbench-llm" }
"""


def test_a_lock_raises_only_the_local_projects_that_move():
    text = release.relock_text(LOCK, {"sprite-packer", "numpy"}, "1.0.0", "1.1.0")
    assert 'name = "sprite-packer"\nversion = "1.1.0"' in text
    assert 'name = "numpy"\nversion = "1.0.0"' in text
    assert 'name = "workbench-llm"\nversion = "1.0.0"' in text


def test_the_repo_moves_most_projects_and_the_go_programs_with_the_app():
    current = release.current_version(REPO)
    moving = release.in_step(REPO, current)
    assert REPO / "apps" / "asset-workbench" / "pyproject.toml" in moving
    assert {REPO / path for path in release.GO_VERSIONS} <= set(moving)
    assert len(moving) > 20


def _packer(monkeypatch: pytest.MonkeyPatch, build: Path, code: int, writes: bool) -> None:
    """release-sources.py stood in for by a run that ends with `code`, its archive written or not."""

    def run(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        if writes:
            Path(args[args.index("--output") + 1]).write_bytes(b"zip")
        return subprocess.CompletedProcess(args, code)

    monkeypatch.setattr(release, "BUILD", build)
    monkeypatch.setattr(release.subprocess, "run", run)


def test_the_sources_are_packed_beside_the_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _packer(monkeypatch, tmp_path, 0, writes=True)
    assert release.pack_sources("1.1.0") == tmp_path / "SmidjaStudio-Setup-1.1.0-sources.zip"


@pytest.mark.parametrize(("code", "writes"), [(1, True), (0, False)])
def test_no_release_without_the_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int, writes: bool
):
    _packer(monkeypatch, tmp_path, code, writes)
    with pytest.raises(release.Refused, match="without them"):
        release.pack_sources("1.1.0")


def _on_the_release(monkeypatch: pytest.MonkeyPatch, *names: str) -> None:
    def run(args: list[str], **_: object) -> str:
        if "view" in args:
            return json.dumps({"assets": [{"name": name} for name in names]})
        return release.TAG_PREFIX + "1.1.0"

    monkeypatch.setattr(release, "run", run)


def test_a_release_that_lacks_the_sources_is_said(monkeypatch: pytest.MonkeyPatch):
    setup = release.setup_name("1.1.0")
    _on_the_release(monkeypatch, setup, setup + ".sha256")
    with pytest.raises(release.Refused, match="sources"):
        release.verify("1.1.0")
    _on_the_release(monkeypatch, setup, setup + ".sha256", release.sources_name("1.1.0"))
    release.verify("1.1.0")


def test_the_setup_must_match_its_checksum(tmp_path: Path):
    setup = tmp_path / "SmidjaStudio-Setup-1.1.0.exe"
    setup.write_bytes(b"setup")
    digest = tmp_path / (setup.name + ".sha256")
    digest.write_text(f"{hashlib.sha256(b'setup').hexdigest()}  {setup.name}")
    release.check_digest(setup, digest)
    setup.write_bytes(b"other")
    with pytest.raises(release.Refused, match="SHA-256"):
        release.check_digest(setup, digest)
