import json
import subprocess
import sys

import pytest
from conftest import write_inputs, write_json
from test_workflow import custom_sampler_video, edit_encoders, img2img, txt2img

from comfy_batch import cli

TWO_FOXES = {"prompts": [{"prompt": "a red fox"}, {"prompt": "a blue fox"}]}


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "comfy_batch", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_runs_a_batch_against_a_stub_comfyui(comfy_server, tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    out = tmp_path / "renders"

    result = run_cli(prompts, "--workflow", workflow, "--host", comfy_server(), "-o", out, "-q")

    assert result.returncode == 0, result.stderr
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["count"] == 2
    assert sorted(p.name for p in out.glob("*.png")) == ["prompt-000_0.png", "prompt-001_0.png"]


def test_cli_dry_run_writes_nothing(tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    out = tmp_path / "renders"

    result = run_cli(prompts, "--workflow", workflow, "-o", out, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "dry run: nothing written" in result.stderr
    assert "would queue 2 generations" in result.stderr
    assert not out.exists()


def test_cli_refuses_to_overwrite_without_force(comfy_server, tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    out = tmp_path / "renders"
    out.mkdir()
    (out / "manifest.json").write_text("{}", encoding="utf-8")

    refused = run_cli(prompts, "--workflow", workflow, "-o", out)
    assert refused.returncode == 2
    assert "--force" in refused.stderr

    forced = run_cli(
        prompts, "--workflow", workflow, "--host", comfy_server(), "-o", out, "--force", "-q"
    )
    assert forced.returncode == 0, forced.stderr


def test_renders_of_an_earlier_run_are_kept_and_counted(comfy_server, tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    out = tmp_path / "renders"
    out.mkdir()
    earlier = ["prompt-001_1.png", "prompt-002_0.png", "prompt-003_0.mp4"]
    for name in ("manifest.json", "mine.png", *earlier):
        (out / name).write_text("{}", encoding="utf-8")
    asked = (prompts, "--workflow", workflow, "--host", comfy_server(), "-o", out, "--force")

    forced = run_cli(*asked)

    assert forced.returncode == 0, forced.stderr
    assert "note: 3 files of an earlier run are still in" in forced.stderr
    assert all((out / name).exists() for name in ("mine.png", *earlier))


def test_cli_reports_a_missing_workflow(tmp_path):
    result = run_cli(tmp_path / "p.json", "--workflow", tmp_path / "nope.json", "--dry-run")
    assert result.returncode == 2
    assert "no such workflow" in result.stderr


def test_cli_needs_prompts(tmp_path):
    workflow = write_json(tmp_path / "workflow.json", txt2img())

    result = run_cli("--workflow", workflow, "--dry-run")
    assert result.returncode == 2
    assert "prompt" in result.stderr


def test_cli_overrides_render_knobs_and_reports_them(tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)

    result = run_cli(
        prompts,
        "--workflow",
        workflow,
        "--dry-run",
        "--steps",
        "35",
        "--cfg",
        "6.0",
        "--negative",
        "blurry, low quality",
    )

    assert result.returncode == 0, result.stderr
    assert "overrode" in result.stderr
    assert "3.steps" in result.stderr and "7.text" in result.stderr


def test_cli_sets_a_negative_kept_in_a_prompt_widget(tmp_path):
    workflow, prompts = write_inputs(tmp_path, edit_encoders(), TWO_FOXES)

    result = run_cli(prompts, "--workflow", workflow, "--dry-run", "--negative", "blurry")

    assert result.returncode == 0, result.stderr
    assert "7.prompt" in result.stderr and "note: left" not in result.stderr


def test_cli_notes_a_size_the_workflow_has_nowhere_to_set(tmp_path):
    workflow, prompts = write_inputs(tmp_path, img2img(), TWO_FOXES)

    result = run_cli(prompts, "--workflow", workflow, "--dry-run", "--size", "768x768")

    assert result.returncode == 0, result.stderr
    assert "no size to set in this workflow" in result.stderr
    assert "note: left size" in result.stderr


def test_ctrl_c_ends_the_command_with_130_and_says_what_was_kept(tmp_path, monkeypatch, capsys):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)

    def stopped_after_one(*, on_progress, **_):
        on_progress(1, 2)
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "run_batch", stopped_after_one)
    code = cli.main([str(prompts), "--workflow", str(workflow), "-o", str(tmp_path / "out")])

    assert code == 130
    assert "stopped: 1 of 2 rendered, written to" in capsys.readouterr().err


def test_cli_notes_a_knob_the_workflow_cannot_take(tmp_path):
    graph = txt2img()
    del graph["3"]["inputs"]["denoise"]  # a KSampler without a denoise widget
    workflow, prompts = write_inputs(tmp_path, graph, ["a fox"])

    result = run_cli(prompts, "--workflow", workflow, "--dry-run", "--denoise", "0.5")

    assert result.returncode == 0, result.stderr
    assert "note: left" in result.stderr
    assert "3.denoise" in result.stderr


@pytest.mark.parametrize("bad", [["--size", "64"], ["--node-map", "wat"]])
def test_cli_rejects_bad_values(tmp_path, bad):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    result = run_cli(prompts, "--workflow", workflow, "--dry-run", *bad)
    assert result.returncode == 2
    assert "error:" in result.stderr


def test_cli_counts_clips_and_tracks_in_its_summary(comfy_server, tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    out = tmp_path / "renders"
    outputs = {
        "12": {"gifs": [{"filename": "wan_00001.mp4", "subfolder": "", "type": "output"}]},
        "14": {"audio": [{"filename": "ComfyUI_00001_.flac", "subfolder": "", "type": "output"}]},
    }

    result = run_cli(
        prompts, "--workflow", workflow, "--host", comfy_server(outputs=outputs), "-o", out
    )

    assert result.returncode == 0, result.stderr
    assert "2 videos, 2 audio tracks from 2 prompts" in result.stderr
    assert sorted(p.suffix for p in out.glob("prompt-*")) == [".flac", ".flac", ".mp4", ".mp4"]


def test_cli_sets_a_custom_sampler_s_steps_on_its_scheduler_and_maps_its_prompt(tmp_path):
    workflow, prompts = write_inputs(
        tmp_path, custom_sampler_video(), ["a fox girl bows"], workflow_name="h3.json"
    )

    result = run_cli(prompts, "--workflow", workflow, "--dry-run", "--steps", "25")

    assert result.returncode == 0, result.stderr
    assert "mapped positive=104" in result.stderr and "seed=121.seed" in result.stderr
    assert "9.steps" in result.stderr


def test_cli_sends_each_prompt_s_lyrics_and_fills_the_rest_from_the_flag(tmp_path):
    from test_workflow import music_graph

    workflow, prompts = write_inputs(
        tmp_path,
        music_graph(),
        {
            "prompts": [
                {"prompt": "a ballad", "lyrics": "[verse]\nmoss on the stairs"},
                {"prompt": "a fanfare"},
            ]
        },
        workflow_name="music3.json",
    )
    out = tmp_path / "renders"

    result = run_cli(prompts, "--workflow", workflow, "--dry-run", "--lyrics", "[intro]", "-o", out)

    assert result.returncode == 0, result.stderr
    assert "mapped positive=13" in result.stderr


def test_cli_notes_lyrics_a_picture_workflow_cannot_take(tmp_path):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)

    result = run_cli(prompts, "--workflow", workflow, "--dry-run", "--lyrics", "[intro]")

    assert result.returncode == 0, result.stderr
    assert "lyrics" in result.stderr
