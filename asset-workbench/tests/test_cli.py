import os
import re
import socket
import urllib.request
import subprocess
import sys


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "asset_workbench", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_reports_a_missing_folder(tmp_path):
    result = run_cli(tmp_path / "ghost")
    assert result.returncode == 2
    assert "no such directory" in result.stderr


def test_cli_rejects_a_bad_port(tmp_path):
    result = run_cli(tmp_path, "--port", "99999")
    assert result.returncode == 2
    assert "--port" in result.stderr


def test_cli_help_lists_the_stages():
    result = run_cli("--help")
    assert result.returncode == 0
    assert "prompts" in result.stdout
    assert "generate" in result.stdout


def test_the_removed_output_flag_is_refused_as_usage(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "asset_workbench", str(tmp_path), "-o", "elsewhere"],
        capture_output=True, text=True,
    )
    assert result.returncode == 2
    assert "unrecognized arguments" in result.stderr


def test_an_unknown_stage_is_refused_as_usage(tmp_path):
    result = run_cli(tmp_path, "--stage", "nowhere")

    assert result.returncode == 2
    assert "invalid choice" in result.stderr


def _serve(tmp_path, *args):
    env = {
        **os.environ,
        "ASSET_WORKBENCH_HOME": str(tmp_path / "home"),
        "SPRITE_WORKBENCH_HOME": str(tmp_path / "no-sprite-home"),
    }
    return subprocess.Popen(
        [sys.executable, "-m", "asset_workbench", *[str(a) for a in args]],
        stderr=subprocess.PIPE, text=True, env=env,
    )


def test_a_launch_serves_the_page_and_exits_cleanly_on_quit(tmp_path):
    process = _serve(tmp_path, tmp_path, "--no-browser")
    try:
        # Text mode reads the banner's leading carriage return as a blank line first.
        seen = []
        match = None
        while match is None:
            line = process.stderr.readline()
            assert line, f"the server exited before announcing itself: {seen}"
            seen.append(line)
            match = re.search(r"at (http://\S+)", line)
        base = match.group(1).split("/?")[0]

        with urllib.request.urlopen(base + "/") as page:
            assert page.status == 200
        urllib.request.urlopen(urllib.request.Request(base + "/quit", method="POST", data=b""))

        assert process.wait(timeout=15) == 0
    finally:
        process.kill()
        process.stderr.close()


def test_a_port_that_is_taken_is_reported_not_a_traceback(tmp_path):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen(1)
        result = run_cli(tmp_path, "--port", taken.getsockname()[1], "--no-browser")

    assert result.returncode == 1
    assert result.stderr.startswith("error:")
    assert "Traceback" not in result.stderr
