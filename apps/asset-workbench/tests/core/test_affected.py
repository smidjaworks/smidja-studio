"""scripts/affected-tests.py and scripts/docker_tests.py: which tests a change picks, that one run
at a time takes the container, and what --failed keeps."""

from __future__ import annotations

import ast
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.page

SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
WB = "apps/asset-workbench"
SRC = f"{WB}/src/asset_workbench"
PAGE = f"{SRC}/ui/static"


def _load(name: str, file: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / file)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


docker_tests = _load("docker_tests", "docker_tests.py")  # affected-tests imports it by this name
affected = _load("affected_tests", "affected-tests.py")


def areas(*paths: str, full: bool = True) -> set[str] | None:
    return affected.plan(paths, full)[0].get(WB, set())


def test_every_module_of_the_page_is_known_to_some_area():
    """One nobody knows runs the whole suite for every change to it."""
    unknown = [name for name in affected.page_importers() if not affected.source_areas(name)]
    assert unknown == []


def test_a_shared_module_picks_the_areas_of_the_places_that_import_it():
    assert areas(f"{PAGE}/shared/replace_set.tsx") >= {"frames", "page", "ui"}
    assert areas(f"{PAGE}/panels/story/story.tsx") == {"catalog", "page", "ui"}
    assert areas(f"{PAGE}/stages/assets/assets.tsx") == {"gallery", "page", "ui"}


def test_a_tools_command_line_checks_the_guide_that_names_its_options():
    assert affected.docs_check(["tools/frame-picker/src/frame_picker/cli.py"])
    assert affected.docs_check(["tools/frame-picker/examples/README.md"])
    assert not affected.docs_check(["tools/frame-picker/tests/test_cli.py"])


def test_a_project_that_is_gone_is_left_out_though_its_folder_is_still_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "libs/no-such-lib/src/no_such_lib/__pycache__").mkdir(parents=True)
    monkeypatch.setattr(affected, "ROOT", tmp_path)

    runs, notes = affected.plan(["libs/no-such-lib/src/no_such_lib/level.py"])

    assert runs == {} and "its project is gone" in notes[0]


def test_a_module_that_is_gone_picks_only_the_static_checks():
    assert areas(f"{PAGE}/shared/no_such_module.tsx") == {"page", "ui"}


@pytest.mark.parametrize(
    "path",
    [
        f"{PAGE}/stages/assets/import_model.ts",
        f"{PAGE}/stages/build/pack/pack_model.ts",
        f"{PAGE}/style.css",
        "docs/guide/html/help.json",
    ],
)
def test_the_page_runs_only_the_regular_tests_that_read_it(path: str):
    """Its places' regular tests are the server's; their browser tests come with --full."""
    assert areas(path, full=False) == {"page", "ui"}
    assert areas(path, f"{SRC}/features/frames/build_flow.py", full=False) == {
        "frames",
        "guard",
        "page",
        "ui",
    }


# How a test reads the page's files, or asks the server for one or for the built guide.
READS_THE_PAGE = re.compile(
    r"/ 'static'|ui/static|\bSTATIC\b|\bJSON_FILE\b|module_source\(|'/guide/|'/build-ui/"
    r"|base \+ '/'|'/(?:app/)?[a-z_]+\.(?:js|css|svg)'"
)


def _names_mark(node: ast.AST, name: str) -> bool:
    return f"pytest.mark.{name}" in ast.unparse(node)


def _unmarked_readers(source: str) -> list[str]:
    """The tests in ``source`` that read the page and lack the `page` mark; "the module" when what
    reads it is shared (a constant, a helper) and nothing in the file has the mark."""
    tree = ast.parse(source)
    if any(isinstance(node, ast.Assign) and _names_mark(node, "page") for node in tree.body):
        return []  # pytestmark: the whole file
    marked = any(_names_mark(node, "page") for node in tree.body)
    wrong: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import | ast.ImportFrom) or not READS_THE_PAGE.search(
            ast.unparse(node)
        ):
            continue
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            if not any(_names_mark(deco, "page") for deco in node.decorator_list):
                wrong.append(node.name)
        elif not marked:
            wrong.append("the module")
    return wrong


def test_a_regular_test_that_reads_the_page_has_the_page_mark():
    """Without it a change of the page alone skips the test."""
    tests = SCRIPTS.parent / WB / "tests"
    wrong = {
        path.relative_to(tests).as_posix(): found
        for path in tests.glob("*/test_*.py")
        if path.parent.name not in ("ui", "atlas", "e2e")
        and (found := _unmarked_readers(path.read_text(encoding="utf-8")))
    }
    assert wrong == {}


def test_every_rule_of_the_table_is_the_first_to_know_some_file():
    """One that matches nothing, or that a rule above always beats, is a rule nobody has."""
    base = SCRIPTS.parent / SRC
    files = [
        path.relative_to(base).as_posix()
        for path in base.rglob("*")
        if path.is_file() and not {"compiled", "__pycache__"} & set(path.parts)
    ]
    rules = [pattern for patterns, _ in affected.SOURCE_AREAS for pattern in patterns]
    first = {next((r for r in rules if re.match(r, file)), None) for file in files}
    assert [rule for rule in rules if rule not in first] == []


def test_a_server_module_picks_the_areas_that_import_it():
    assert areas(f"{SRC}/studio.py") >= {"catalog", "core", "frames", "gallery", "make", "refine"}
    assert areas(f"{SRC}/services/registry.py") >= {"core", "frames", "gallery", "make"}
    # Reached through the package that passes its names on, and by a feature's own tests elsewhere.
    assert "gallery" in affected.server_importers()["catalog/repository/library.py"]
    assert affected.server_importers()["features/make/backgrounds.py"] >= {"frames", "make"}


def test_the_narrow_rules_come_before_the_folders_they_sit_in():
    assert areas(f"{SRC}/catalog/library_query.py") >= {"catalog", "gallery"}
    assert areas(f"{SRC}/catalog/repository/tags.py") >= {"catalog", "frames", "gallery", "make"}
    assert areas(f"{SRC}/features/make/backgrounds.py") >= {"frames", "gallery", "make"}


@pytest.mark.parametrize("full", [False, True])
def test_any_change_of_python_runs_the_tests_that_read_the_whole_source(full: bool):
    for path in (
        f"{SRC}/features/frames/build_flow.py",
        "libs/sprite-workbench/src/sprite_workbench/crop.py",
        "tools/frame-sizer/src/frame_sizer/cli.py",
    ):
        wanted = areas(path, full=full)
        assert wanted is not None and "guard" in wanted, path
        assert "guard" in affected.command(WB, wanted, True, full)[-1]
    for path in (f"{PAGE}/lib/api.ts", f"{WB}/tests/frames/test_build.py"):
        assert "guard" not in (areas(path, full=full) or set()), path


def test_what_one_area_holds_runs_that_area_alone():
    assert areas(f"{WB}/installer/build.ps1", f"{WB}/Taskfile.yml") == set()
    assert areas(f"{WB}/installer/licenses/opus.txt") == {"core"}
    assert areas("THIRD_PARTY_NOTICES.md") == {"core"}
    assert areas("scripts/release-sources.py") == {"core"}
    assert areas(f"{WB}/branding/smidja-studio/anvil_sheet.py") == {"core"}
    assert areas(f"{SRC}/platforms/linux.py") == {"core", "guard"}
    assert areas(f"{SRC}/agent_words.py") >= {"core", "make"}
    assert areas(f"{SRC}/audit/store.py") >= {"core", "gallery", "llm", "make", "refine"}


def test_a_new_error_code_runs_what_reads_the_table_and_a_handler_every_area():
    assert areas(affected.ERRORS) is None
    assert affected.plan([affected.ERRORS], codes_only=True)[0][WB] == {"core", "ui", "guard"}
    before = (SCRIPTS.parent / affected.ERRORS).read_bytes()
    table = before.index(b"**STAGE_CODES,")
    added = before[:table] + b'"new.code": ("name",),\n    ' + before[table:]
    handler = before.replace(b"status_code=502", b"status_code=503")
    assert added != before != handler
    assert affected._without_codes(before) == affected._without_codes(added)
    assert affected._without_codes(before) != affected._without_codes(handler)


@pytest.mark.parametrize(
    ("project", "file"),
    [
        ("libs/export-model", "src/export_model/schema/sheet.schema.json"),
        ("libs/sprite-workbench", ".basedpyright/baseline.json"),
        ("libs/workbench-agent", "uv.lock"),
    ],
)
def test_whatever_changes_in_a_lib_runs_its_own_tests(project: str, file: str):
    assert affected.plan([f"{project}/{file}"])[0].get(project, "not run") is None


def test_the_licences_the_guide_prints_check_the_built_guide():
    assert affected.docs_check([f"{SRC}/model_licences.json"])
    assert affected.docs_check([f"{SRC}/model_catalog.json"]) == []


def _steps(monkeypatch: pytest.MonkeyPatch, *paths: str, platform: str = "win32") -> list[str]:
    monkeypatch.setattr(affected.sys, "platform", platform)
    runs, _ = affected.plan(paths, full=False)
    return [label for label, *_ in affected._test_steps(runs, False, paths, docker=True)]


def test_the_windows_tests_run_only_for_a_change_they_can_notice(monkeypatch: pytest.MonkeyPatch):
    label = f"{WB} windows"
    assert label not in _steps(monkeypatch, f"{PAGE}/lib/api.ts")
    assert label not in _steps(monkeypatch, f"{SRC}/features/frames/build_flow.py")
    assert label in _steps(monkeypatch, f"{SRC}/services/updates.py")
    assert label in _steps(monkeypatch, f"{WB}/{affected.windows_tests()[0]}")
    assert label in _steps(monkeypatch, f"{WB}/uv.lock")


def test_workbench_fs_is_tested_on_windows_too(monkeypatch: pytest.MonkeyPatch):
    label, path = "libs/workbench-fs windows", "libs/workbench-fs/src/workbench_fs/windows.py"
    assert label in _steps(monkeypatch, path)
    assert label not in _steps(monkeypatch, path, platform="linux")
    assert label not in _steps(monkeypatch, "libs/workbench-flags/uv.lock")
    assert (SCRIPTS.parent / affected.FS / affected.FS_WINDOWS[-1]).is_file()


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


def test_with_no_engine_the_runner_runs_nothing_unless_told_to_run_here(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    ran: list[object] = []

    def record(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        ran.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(docker_tests, "docker_ready", lambda: False)
    monkeypatch.setattr(docker_tests.subprocess, "run", record)
    assert docker_tests.main(["tools/frame-sizer", "-x"]) == 2
    assert ran == [] and "nothing was run" in capsys.readouterr().out
    assert docker_tests.main(["--host", "tools/frame-sizer", "-x"]) == 0
    assert ran == [["uv", "run", "pytest", "-x"]]


def test_only_the_volume_of_a_checkout_that_is_gone_may_go(tmp_path: Path):
    here, gone = tmp_path / "here", tmp_path / "gone"
    here.mkdir()
    clone = tmp_path / "another-clone"
    clone.mkdir()
    of = docker_tests.venvs_volume
    volumes = {
        of(here): "",  # made before volumes had a label, a checkout of this clone
        of(clone): str(clone),  # not of this clone, but its folder is there
        of(gone): str(gone),
        f"{docker_tests.VENVS}0123456789": "",
        "smidja-tests-cache": "",
        "postgres-data": str(gone),
    }
    assert docker_tests.gone_volumes(volumes, [here]) == {
        of(gone): str(gone),
        f"{docker_tests.VENVS}0123456789": "",
    }


def test_pruning_lists_and_removes_only_when_told(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    left = docker_tests.venvs_volume("gone")
    ran: list[list[str]] = []

    def record(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        ran.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(docker_tests, "docker_ready", lambda: True)
    monkeypatch.setattr(docker_tests, "_checkouts", list)
    monkeypatch.setattr(docker_tests, "_venvs_volumes", lambda: {left: "", "other": ""})
    monkeypatch.setattr(docker_tests.subprocess, "run", record)
    assert docker_tests.main(["--prune"]) == 0
    assert left in capsys.readouterr().out and ran == []
    assert docker_tests.main(["--prune", "--all"]) == 2 and ran == []
    assert docker_tests.main(["--prune", "--remove"]) == 0
    assert ran == [["docker", "volume", "rm", left]]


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
