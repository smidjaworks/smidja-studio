"""What the server asks of the operating system: each platform's answers, and that nobody else
asks the system (ADR 0010)."""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath

import pytest

from asset_workbench import platforms
from asset_workbench.platforms import linux
from asset_workbench.platforms.linux import show_items
from asset_workbench.platforms.windows import explorer_line

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"
OWN = SRC / "platforms"
WINDOWS, LINUX, MAC = (platforms.for_name(name) for name in ("win32", "linux", "darwin"))

# What says which system this is, or calls one system's own API.
ASKS_THE_SYSTEM = {"sys.platform", "os.name", "os.startfile", "ctypes.windll", "ctypes.WinDLL"}
SYSTEM_MODULES = {"winreg", "msvcrt", "_winapi", "fcntl", "termios"}
SYSTEM_KEYWORDS = {"creationflags", "start_new_session", "preexec_fn"}


def _asks(tree: ast.AST) -> list[str]:
    """What in ``tree`` asks the system itself."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if f"{node.value.id}.{node.attr}" in ASKS_THE_SYSTEM:
                found.append(f"{node.value.id}.{node.attr}")
        elif isinstance(node, ast.Import):
            found += [a.name for a in node.names if a.name in SYSTEM_MODULES]
        elif isinstance(node, ast.ImportFrom) and node.module in SYSTEM_MODULES:
            found.append(node.module)
        elif isinstance(node, ast.keyword) and node.arg in SYSTEM_KEYWORDS:
            found.append(f"{node.arg}=")
    return found


@pytest.mark.guard
def test_only_the_platforms_package_asks_which_system_this_is():
    wrong = []
    for path in sorted(SRC.rglob("*.py")):
        if OWN in path.parents:
            continue
        for asked in _asks(ast.parse(path.read_text(encoding="utf-8"))):
            wrong.append(f"{path.relative_to(SRC).as_posix()}: {asked}")
    assert not wrong, "ask asset_workbench.platforms instead (ADR 0010):\n" + "\n".join(wrong)


@pytest.mark.guard
def test_only_workbench_fs_compares_paths_and_reads_typed_ones():
    # A migration stays as it was when it ran.
    files = (p for p in sorted(SRC.rglob("*.py")) if "migrations" not in p.parts)
    wrong = [
        f"{path.relative_to(SRC).as_posix()}: {word}"
        for path in files
        for word in ("os.path.normcase", ".expanduser(", "os.path.expandvars")
        if word in path.read_text(encoding="utf-8")
    ]
    assert not wrong, "ask workbench_fs.current() instead (ADR 0011):\n" + "\n".join(wrong)


def test_the_current_platform_is_the_one_this_runs_on():
    assert platforms.current().name == sys.platform


@pytest.mark.parametrize("name", ["win32", "linux", "darwin"])
def test_every_platform_loads_on_any_system(name):
    assert platforms.for_name(name).name == name


def test_a_command_run_unseen_answers_what_it_printed_and_is_killed_past_its_time(tmp_path):
    here = platforms.current().processes
    printed = [sys.executable, "-c", "import os; print(os.getcwd()); raise SystemExit(3)"]
    done = here.run_unseen(printed, cwd=tmp_path, env=os.environ, timeout=60)
    assert done.returncode == 3
    assert Path(done.stdout.strip()).resolve() == tmp_path.resolve()
    with pytest.raises(subprocess.TimeoutExpired):
        slow = [sys.executable, "-c", "import time; time.sleep(60)"]
        here.run_unseen(slow, cwd=tmp_path, env=os.environ, timeout=0.5)


def test_a_command_run_unseen_is_killed_once_nobody_waits_for_it(tmp_path):
    late = tmp_path / "late.txt"
    started = tmp_path / "started.txt"
    writes = (
        "import pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text('x'); "
        "time.sleep(3); pathlib.Path(sys.argv[2]).write_text('x')"
    )
    command = [sys.executable, "-c", writes, str(started), str(late)]
    begun = time.monotonic()
    with pytest.raises(platforms.Stopped):
        platforms.current().processes.run_unseen(
            command, cwd=tmp_path, env=os.environ, timeout=60, left=started.exists
        )
    assert time.monotonic() - begun < 3
    time.sleep(3)
    assert not late.exists()


def test_a_program_beside_the_workbench_runs_until_it_is_stopped(tmp_path):
    says = tmp_path / "says.log"
    script = "import os, time; print(os.getcwd(), flush=True); time.sleep(60)"
    run = platforms.current().processes.run_beside
    runs = run([sys.executable, "-c", script], cwd=tmp_path, env=os.environ, says=says)
    until = time.monotonic() + 20
    while not says.read_text() and time.monotonic() < until:
        time.sleep(0.05)
    assert Path(says.read_text().strip()).resolve() == tmp_path.resolve()
    assert not runs.has_ended()
    runs.stop()
    assert runs.has_ended()


def test_an_environments_interpreter_is_where_each_system_puts_it():
    assert WINDOWS.programs.python_in(Path("v")) == Path("v/Scripts/python.exe")
    assert LINUX.programs.python_in(Path("v")) == Path("v/bin/python")


def test_a_command_that_prints_more_than_a_pipe_holds_is_read_to_its_end(tmp_path):
    much = [sys.executable, "-c", "print('x' * 1_000_000)"]
    done = platforms.current().processes.run_unseen(
        much, cwd=tmp_path, env=os.environ, timeout=60, left=lambda: False
    )
    assert len(done.stdout.strip()) == 1_000_000


def test_explorer_shows_a_file_selected_its_path_always_quoted():
    # One command line, the path always quoted: Explorer splits on a comma as on a space.
    for path in (Path("C:/a b/c.png"), Path("C:/g/hero,idle.png")):
        assert explorer_line(path) == f'explorer /select,"{path}"'


def test_linux_asks_the_file_manager_for_a_file_by_an_address_with_no_comma_in_it():
    # dbus-send reads a comma as the next address.
    asked = show_items(PurePosixPath("/games/fox run/hero,idle.png"))
    assert "array:string:file:///games/fox%20run/hero%2Cidle.png" in asked


@pytest.mark.parametrize("answers", [0, 1, None])
def test_linux_opens_the_folder_where_no_file_manager_answers(tmp_path, monkeypatch, answers):
    def run(command: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        if answers is None:
            raise FileNotFoundError("dbus-send")
        return subprocess.CompletedProcess(command, answers)

    opened: list[Path] = []
    monkeypatch.setattr(linux.subprocess, "run", run)
    monkeypatch.setattr(LINUX.processes, "open_folder", opened.append)
    LINUX.processes.reveal(tmp_path / "frame.png")
    assert opened == ([] if answers == 0 else [tmp_path])


def test_windows_programs_live_under_program_files_and_the_local_programs_folder(tmp_path):
    env = {"PROGRAMFILES": "C:/pf", "PROGRAMFILES(X86)": "C:/pf86", "LOCALAPPDATA": "C:/me"}
    roots = WINDOWS.programs.roots(env)
    assert roots == [Path("C:/pf"), Path("C:/pf86"), Path("C:/me") / "Programs"]
    assert WINDOWS.programs.steam(env)[0] == Path("C:/pf/Steam")


def test_linux_programs_live_in_the_home_in_opt_and_in_flatpaks_folder():
    roots = LINUX.programs.roots({"HOME": "/home/fox"})
    assert Path("/home/fox/.local/bin") in roots and Path("/opt") in roots
    assert Path("/var/lib/flatpak/exports/bin") in roots


def test_a_program_picked_on_windows_is_an_exe(tmp_path):
    assert WINDOWS.programs.is_program(tmp_path / "Aseprite.EXE")
    assert not WINDOWS.programs.is_program(tmp_path / "aseprite.sh")
    assert WINDOWS.programs.endings == ("exe",) and LINUX.programs.endings == ()


@pytest.mark.skipif(os.name == "nt", reason="Windows has no sessions of processes")
def test_a_program_started_on_linux_is_in_a_session_of_its_own(tmp_path):
    # The window ends the server's process group as it quits; an editor must outlive that.
    said = tmp_path / "session"
    script = f"import os; open({str(said)!r}, 'w').write(str(os.getsid(0)))"
    LINUX.processes.launch_detached([sys.executable, "-c", script])
    until = time.monotonic() + 20
    while not (said.is_file() and said.read_text()) and time.monotonic() < until:
        time.sleep(0.05)
    assert int(said.read_text()) != os.getsid(0)


def test_the_setup_install_is_the_embeddable_python_with_its_pth(tmp_path):
    python = tmp_path / "runtime" / "pythonw.exe"
    python.parent.mkdir()
    assert not WINDOWS.install.is_setup(python)
    (python.parent / "python311._pth").write_text("python311.zip\n.\n", encoding="utf-8")
    assert WINDOWS.install.is_setup(python)
    assert not LINUX.install.is_setup(python)
