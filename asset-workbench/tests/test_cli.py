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
