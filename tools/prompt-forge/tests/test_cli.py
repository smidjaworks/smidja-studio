import json
import subprocess
import sys

import pytest


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "prompt_forge", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,  # the exit code is what several of these tests assert on
    )


def test_cli_runs_end_to_end_against_a_stub_model(chat_server, tmp_path):
    base_url = chat_server()
    out = tmp_path / "prompts.json"

    result = run_cli(
        "a 2D pixel art sprite of a deer",
        "-o",
        out,
        "--model",
        "stub",
        "--base-url",
        base_url,
    )

    assert result.returncode == 0, result.stderr
    assert "8 qwen variation prompts" in result.stderr
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["count"] == 8
    assert manifest["settings"]["target_model"] == "qwen"


def test_cli_dry_run_writes_nothing(tmp_path):
    out = tmp_path / "prompts.json"
    result = run_cli("a deer", "-o", out, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "dry run: nothing written" in result.stderr
    assert not out.exists()


def test_cli_takes_rules_inline_or_from_a_file(tmp_path):
    inline = run_cli("a deer", "--rules", "no wings", "--dry-run")
    assert inline.returncode == 0, inline.stderr

    rules_file = tmp_path / "rules.txt"
    rules_file.write_text("under 40 words", encoding="utf-8")
    from_file = run_cli("a deer", "--rules", f"@{rules_file}", "--dry-run")
    assert from_file.returncode == 0, from_file.stderr


def test_cli_reads_a_file_with_a_bom_and_refuses_one_that_is_not_utf8(tmp_path):
    bom = tmp_path / "bom.txt"
    bom.write_text("under 40 words", encoding="utf-8-sig")
    read = run_cli("a deer", "--rules", f"@{bom}", "--dry-run")
    assert read.returncode == 0, read.stderr
    assert "rules: under 40 words" in read.stderr

    wide = tmp_path / "wide.txt"
    wide.write_text("under 40 words", encoding="utf-16")
    refused = run_cli("a deer", "--rules", f"@{wide}", "--dry-run")
    assert refused.returncode == 2
    assert refused.stderr.startswith("error:") and "not UTF-8 text" in refused.stderr


def test_cli_refuses_rules_from_a_missing_file(tmp_path):
    result = run_cli("a deer", "--rules", f"@{tmp_path / 'nope.txt'}", "--dry-run")

    assert result.returncode == 2
    assert result.stderr.startswith("error:")


def test_cli_reads_the_prompts_to_avoid_from_an_earlier_file(tmp_path):
    earlier = tmp_path / "earlier.json"
    earlier.write_text(json.dumps({"prompts": [{"prompt": "a small fawn"}]}), encoding="utf-8")

    result = run_cli("a deer", "--avoid-existing", earlier, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "avoiding 1 existing prompts" in result.stderr


def test_cli_refuses_an_avoid_file_that_is_not_a_prompts_file(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("[1, 2]", encoding="utf-8")

    result = run_cli("a deer", "--avoid-existing", bad, "--dry-run")

    assert result.returncode == 2
    assert result.stderr.startswith("error:")


def test_cli_refuses_to_overwrite_without_force(chat_server, tmp_path):
    out = tmp_path / "prompts.json"
    out.write_text("mine", encoding="utf-8")

    refused = run_cli("a deer", "-o", out, "--model", "stub")
    assert refused.returncode == 2
    assert "--force" in refused.stderr

    forced = run_cli("a deer", "-o", out, "--model", "stub", "--base-url", chat_server(), "--force")
    assert forced.returncode == 0, forced.stderr


def test_cli_needs_an_anchor_or_an_idea():
    result = run_cli("--dry-run")

    assert result.returncode == 2
    assert "error:" in result.stderr


def test_cli_needs_a_model_for_a_real_run():
    result = run_cli("a deer")

    assert result.returncode == 2
    assert "--model" in result.stderr


@pytest.mark.parametrize("bad", [["--count", "0"], ["--temperature", "-1"]])
def test_cli_rejects_bad_values(bad):
    result = run_cli("a deer", "--dry-run", *bad)
    assert result.returncode == 2
    assert "error:" in result.stderr


def test_cli_notes_when_the_model_returns_fewer_than_asked(chat_server, tmp_path):
    short = '{"variations": [{"prompt": "a deer"}, {"prompt": "a fawn"}]}'
    out = tmp_path / "prompts.json"

    result = run_cli(
        "a deer", "-o", out, "-n", 8, "--model", "stub", "--base-url", chat_server(short)
    )

    assert result.returncode == 0, result.stderr
    assert "asked for 8" in result.stderr


def test_cli_prints_the_prompts_when_they_cannot_be_saved(chat_server, tmp_path):
    base_url = chat_server()
    (tmp_path / "a-file").write_text("", encoding="utf-8")
    out = tmp_path / "a-file" / "prompts.json"  # its folder is a file: the save fails

    result = run_cli("a deer", "-o", out, "--model", "stub", "--base-url", base_url)

    assert result.returncode == 1
    assert "could not write" in result.stderr
    assert json.loads(result.stdout)["count"] == 8


FORGE = """+++
id = "flux"
name = "FLUX.1"
description = "one paragraph per prompt"
kind = "image"
+++
# FLUX.1

One paragraph per prompt.
"""


def test_cli_writes_for_a_forge_added_from_a_folder(tmp_path):
    folder = tmp_path / "forges"
    folder.mkdir()
    (folder / "flux.md").write_text(FORGE, encoding="utf-8")

    result = run_cli("a deer", "--forge", folder, "--target-model", "flux", "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "8 flux variation prompts" in result.stderr


def test_cli_takes_a_forge_file_as_the_target_model(tmp_path):
    forge = tmp_path / "flux.md"
    forge.write_text(FORGE, encoding="utf-8")

    result = run_cli("a deer", "--target-model", forge, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "8 flux variation prompts" in result.stderr


def test_cli_refuses_a_target_model_that_is_no_forge():
    result = run_cli("a deer", "--target-model", "dalle", "--dry-run")

    assert result.returncode == 2
    assert result.stderr.startswith("error: --target-model must be a forge's id (h3, music, qwen)")


def test_cli_refuses_a_forge_folder_holding_a_bad_file(tmp_path):
    (tmp_path / "skill.md").write_text("---\nname: a-skill\n---\n# Skill\n", encoding="utf-8")

    result = run_cli("a deer", "--forge", tmp_path, "--dry-run")

    assert result.returncode == 2
    assert "skill.md does not open with front matter" in result.stderr


def test_cli_checks_a_forge_file(tmp_path):
    forge = tmp_path / "flux.md"
    forge.write_text(FORGE, encoding="utf-8")

    good = run_cli("--check", forge)
    bad = run_cli("--check", tmp_path / "missing.md")

    assert good.returncode == 0, good.stderr
    assert good.stdout.split() == ["id", "flux", "name", "FLUX.1", "kind", "image"]
    assert bad.returncode == 2 and bad.stderr.startswith("error:")
