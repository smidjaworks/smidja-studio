import os
import re
import socket
import urllib.request
import subprocess
import sys

import pytest


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "asset_workbench", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("args, message", [
    (["ghost"], "no such directory"),
    ([".", "--port", "99999"], "--port"),
    ([".", "-o", "elsewhere"], "unrecognized arguments"),
    ([".", "--stage", "nowhere"], "invalid choice"),
])
def test_cli_refuses_bad_usage_with_exit_2(tmp_path, args, message):
    result = subprocess.run(
        [sys.executable, "-m", "asset_workbench", *args],
        capture_output=True, text=True, check=False, cwd=tmp_path,
    )
    assert result.returncode == 2
    assert message in result.stderr


def test_cli_help_lists_the_stages():
    result = run_cli("--help")
    assert result.returncode == 0
    assert "prompts" in result.stdout
    assert "generate" in result.stdout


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
