"""scripts/release.py, the release flow (CONTRIBUTING.md, Releasing): the version raised in
every project, the changelog cut into the release notes, the setup's checksum checked. Tag,
push and publish talk to GitHub and are not run here."""

from __future__ import annotations

import hashlib
import importlib.util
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

LOG = """# Changelog

Intro.

## Unreleased

### Added

- **A thing.** It works.

### Fixed

- A bug.

## 1.0.0 — 2026-11-20

### Added

- The first.
"""


def test_unreleased_becomes_the_version_and_an_empty_one_goes_above():
    text, notes = release.cut_changelog(LOG, "1.1.0", "2026-12-01")
    assert "## Unreleased\n\n## 1.1.0 — 2026-12-01\n\n### Added" in text
    assert notes.startswith("### Added") and notes.endswith("- A bug.")
    assert "The first." in text and "The first." not in notes


def test_a_section_written_ahead_is_dated_once_unreleased_is_folded_in():
    log = "# Changelog\n\n## Unreleased\n\n## 1.0.0 — not tagged yet\n\nThe first release.\n"
    text, notes = release.cut_changelog(log, "1.0.0", "2026-11-20")
    assert "## 1.0.0 — 2026-11-20\n\nThe first release." in text
    assert "not tagged yet" not in text and notes == "The first release."


def test_a_section_written_ahead_waits_for_unreleased_to_be_folded():
    log = "## Unreleased\n\n- Pending.\n\n## 1.0.0 — not tagged yet\n\nThe first.\n"
    with pytest.raises(release.Refused, match="fold"):
        release.cut_changelog(log, "1.0.0", "2026-11-20")


def test_nothing_unreleased_is_refused():
    with pytest.raises(release.Refused, match="empty"):
        release.cut_changelog("## Unreleased\n\n## 1.0.0 — 2026-11-20\n", "1.0.1", "2026-12-01")


def test_a_version_already_in_the_changelog_is_refused():
    with pytest.raises(release.Refused, match="already"):
        release.cut_changelog(LOG, "1.0.0", "2026-12-01")


def test_the_notes_say_how_to_install_the_unsigned_setup():
    notes = release.notes_text("- A bug.", "1.1.0")
    assert notes.startswith("- A bug.")
    assert "SmidjaStudio-Setup-1.1.0.exe" in notes and "Run anyway" in notes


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
    go = tmp_path / release.GO_VERSION
    go.parent.mkdir(parents=True)
    go.write_text('package main\n\nconst Version = "1.0.0"\n')
    assert set(release.bump(tmp_path, "1.1.0", "1.0.0")) == {app, tool, go}
    for path in (app, tool):
        assert 'version = "1.1.0"' in path.read_text() and 'version = "9"' in path.read_text()
    assert 'version = "2.1.0"' in own.read_text()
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


def test_the_repo_moves_most_projects_and_the_mcp_binary_with_the_app():
    current = release.current_version(REPO)
    moving = release.in_step(REPO, current)
    assert REPO / "apps" / "asset-workbench" / "pyproject.toml" in moving
    assert REPO / release.GO_VERSION in moving
    assert len(moving) > 20


def test_the_setup_must_match_its_checksum(tmp_path: Path):
    setup = tmp_path / "SmidjaStudio-Setup-1.1.0.exe"
    setup.write_bytes(b"setup")
    digest = tmp_path / (setup.name + ".sha256")
    digest.write_text(f"{hashlib.sha256(b'setup').hexdigest()}  {setup.name}")
    release.check_digest(setup, digest)
    setup.write_bytes(b"other")
    with pytest.raises(release.Refused, match="SHA-256"):
        release.check_digest(setup, digest)
