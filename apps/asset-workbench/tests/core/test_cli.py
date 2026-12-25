import os
import re
import socket
import subprocess
import sys
import urllib.request

import pytest

from asset_workbench.cli import main


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "asset_workbench", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
    )


def in_process(capsys, *args):
    """``main`` called here rather than in a new Python: only usage, no server, so the second
    of importing the app again is not worth paying. (exit code, stdout, stderr)"""
    try:
        code = main([str(a) for a in args])
    except SystemExit as exit:  # argparse's own refusals and --help
        code = exit.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.mark.parametrize(
    "args, message",
    [
        (["ghost"], "no such directory"),
        ([".", "--port", "99999"], "--port"),
        ([".", "-o", "elsewhere"], "unrecognized arguments"),
        ([".", "--stage", "nowhere"], "invalid choice"),
    ],
)
def test_cli_refuses_bad_usage_with_exit_2(tmp_path, monkeypatch, capsys, args, message):
    monkeypatch.chdir(tmp_path)
    code, _, err = in_process(capsys, *args)
    assert code == 2
    assert message in err


def test_cli_help_lists_the_stages(capsys):
    code, out, _ = in_process(capsys, "--help")
    assert code == 0
    assert "prompts" in out
    assert "generate" in out


def _serve(tmp_path, *args):
    env = {
        **os.environ,
        "ASSET_WORKBENCH_HOME": str(tmp_path / "home"),
    }
    return subprocess.Popen(
        [sys.executable, "-m", "asset_workbench", *[str(a) for a in args]],
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )


@pytest.mark.page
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
        with urllib.request.urlopen(
            urllib.request.Request(base + "/quit", method="POST", data=b"")
        ):
            pass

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
