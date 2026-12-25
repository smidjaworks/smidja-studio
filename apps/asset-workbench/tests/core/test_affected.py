"""scripts/affected-tests.py and scripts/docker_tests.py: which tests a change picks, that one run
at a time takes the container, and what --failed keeps."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
WB = "apps/asset-workbench"
PAGE = f"{WB}/src/asset_workbench/ui/static"


def _load(name: str, file: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / file)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


docker_tests = _load("docker_tests", "docker_tests.py")  # affected-tests imports it by this name
affected = _load("affected_tests", "affected-tests.py")


def areas(*paths: str) -> set[str] | None:
    return affected.plan(paths)[0].get(WB, set())


def test_every_module_of_the_page_is_known_to_some_area():
    """One nobody knows runs the whole suite for every change to it."""
    unknown = [name for name in affected.page_importers() if not affected.source_areas(name)]
    assert unknown == []


def test_a_shared_module_picks_the_areas_of_the_places_that_import_it():
    assert areas(f"{PAGE}/shared/replace_set.tsx") >= {"frames", "ui"}
    assert areas(f"{PAGE}/panels/level/split.tsx") == {"catalog", "export", "ui"}
    assert areas(f"{PAGE}/stages/assets/assets.tsx") == {"gallery", "ui"}


def test_a_module_that_is_gone_picks_only_the_static_checks():
    assert areas(f"{PAGE}/shared/no_such_module.tsx") == {"ui"}


def test_what_reaches_everything_still_runs_every_area():
    assert areas(f"{WB}/uv.lock") is None
    assert areas(f"{WB}/tests/conftest.py") is None
    assert areas(f"{WB}/src/asset_workbench/web/app.py") is None


def test_a_change_runs_its_areas_regular_tests_and_the_smoke_set():
    assert affected.command(WB, {"frames"}, True, full=False)[-1] == (
        "(((frames) and not e2e) or smoke) and (not windows)"
    )
    assert affected.command(WB, None, True, full=False)[-1] == (
        "(not e2e or smoke) and (not windows)"
    )
    assert affected.command(WB, {"frames"}, True, full=True)[-1] == "(frames) and (not windows)"
    assert affected.command(WB, None, True, full=True)[-1] == "not windows"


def test_an_edited_browser_test_runs_and_its_helpers_do_not_count_as_one():
    here = "tests/e2e/core/test_smoke.py"
    paths = [f"{WB}/{here}", f"{WB}/tests/e2e/conftest.py", f"{WB}/tests/e2e/core/test_gone.py"]
    assert affected.edited_browser_tests(paths) == [here]


def test_the_windows_tests_are_found_by_their_mark():
    found = affected.windows_tests()
    assert "tests/core/test_affected.py" not in found
    assert all((SCRIPTS.parent / WB / path).is_file() for path in found) and found


def test_failed_reruns_each_project_that_failed_once_over_its_failed_tests():
    kept = [
        [WB, WB, True],
        [f"{WB} edited browser tests", WB, True],
        [f"{WB} windows", WB, False],
        ["tools/sprite-packer", "tools/sprite-packer", True],
        ["apps/workbench-mcp", "apps/workbench-mcp", True],
    ]
    steps = affected._failed_steps(kept, docker=True)
    assert [(label, boxed) for label, _, _, boxed in steps] == [
        (WB, True),
        (f"{WB} windows", False),
        ("tools/sprite-packer", True),
        ("apps/workbench-mcp", True),
    ]
    commands = [cmd for _, _, cmd, _ in steps]
    assert all("--lf" in cmd for cmd in commands[:3])
    assert commands[0][-1] == "not windows" and commands[1][-1] == "windows"
    assert commands[3] == ["sh", "test.sh"]


def test_what_failed_is_kept_until_a_run_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    kept = tmp_path / "out" / "tests-failed.json"
    monkeypatch.setattr(affected, "LAST_FAILED", kept)
    steps = [(WB, WB, ["pytest"], True), ("tools/x", "tools/x", ["pytest"], True)]
    affected._keep_failed(steps, ["tools/x", "ruff check"])
    assert affected.json.loads(kept.read_text("utf-8")) == [["tools/x", "tools/x", True]]
    affected._keep_failed(steps, [])
    assert not kept.exists()


def test_a_run_waits_for_the_one_before_it_and_again_when_it_loses_the_start(
    monkeypatch: pytest.MonkeyPatch,
):
    others = iter(["first (Up 1 minute)", None, "second (Up 1 second)", "second", None])
    codes = iter([docker_tests.NOT_STARTED, 0])
    monkeypatch.setattr(docker_tests, "running", lambda: next(others))
    monkeypatch.setattr(docker_tests.time, "sleep", lambda _: None)
    monkeypatch.setattr(docker_tests, "_fed", lambda *_: next(codes))
    assert docker_tests.run_boxed(["docker", "run"], b"") == 0
    assert next(others, "none left") == "none left"


def test_a_start_that_loses_the_name_to_a_run_not_listed_yet_is_tried_again(
    monkeypatch: pytest.MonkeyPatch,
):
    codes = iter([docker_tests.NOT_STARTED, docker_tests.NOT_STARTED, 0])
    monkeypatch.setattr(docker_tests, "running", lambda: None)
    monkeypatch.setattr(docker_tests.time, "sleep", lambda _: None)
    monkeypatch.setattr(docker_tests, "_fed", lambda *_: next(codes))
    assert docker_tests.run_boxed(["docker", "run"], b"") == 0


def test_a_container_that_never_starts_is_given_up(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(docker_tests, "running", lambda: None)
    monkeypatch.setattr(docker_tests.time, "sleep", lambda _: None)
    monkeypatch.setattr(docker_tests, "_fed", lambda *_: docker_tests.NOT_STARTED)
    assert docker_tests.run_boxed(["docker", "run"], b"") == docker_tests.NOT_STARTED


def test_what_a_run_compiles_outlives_its_container():
    """Under /venvs, this checkout's volume: every other folder goes with the container."""
    ran = docker_tests.in_docker("smidja-tests:0372a6", WB, ["uv", "run", "pytest"])
    assert "PYTHONPYCACHEPREFIX=/venvs/.pycache" in ran
    assert f"{docker_tests.VOLUMES[0].split(':')[0]}:/venvs" in ran


def test_only_the_runners_containers_count_as_a_run(monkeypatch: pytest.MonkeyPatch):
    rows = "postgres:16\tdb (Up 9 days)\nsmidja-tests:0372a6\tcool_tesla (Up 5 minutes)\n"
    monkeypatch.setattr(
        docker_tests.subprocess,
        "run",
        lambda *_, **__: subprocess.CompletedProcess([], 0, stdout=rows),
    )
    assert docker_tests.running() == "cool_tesla (Up 5 minutes)"


def test_a_run_takes_three_cores_unless_told(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(docker_tests.os, "cpu_count", lambda: 20)
    monkeypatch.delenv("AW_TEST_CPUS", raising=False)
    assert docker_tests.cpus() == "3"
    monkeypatch.setenv("AW_TEST_CPUS", "6")
    assert docker_tests.cpus() == "6"
    monkeypatch.setattr(docker_tests.os, "cpu_count", lambda: 2)
    assert docker_tests.cpus() == "2"
