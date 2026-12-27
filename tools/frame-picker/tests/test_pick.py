"""The picking pipeline, end to end."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import scene
from PIL import ImageFilter

from frame_picker.metrics import stats_for
from frame_picker.pick import (
    group_frames,
    pick_frames,
    representative,
    write_picks,
    write_selected,
)
from frame_picker.unique import HashDistance

SIZE = 256
RUNS = 5
PER_RUN = 6
SHARP_AT = 3  # which frame of each run is the one in focus


@pytest.fixture(scope="module")
def frames(tmp_path_factory) -> tuple[Path, list[str]]:
    """Five distinct shots, six near-identical frames each, one sharp per shot.

    This is the shape the tool exists for: a capture where almost everything is
    a repeat of the frame before it, and the frame actually worth keeping is
    buried somewhere in the middle of the run.
    """
    folder = tmp_path_factory.mktemp("frames")
    planted: list[str] = []

    index = 0
    for run in range(RUNS):
        base = scene(run)
        blurred = base.filter(ImageFilter.GaussianBlur(radius=4))
        for position in range(PER_RUN):
            name = f"frame_{index:06d}.png"
            sharp = position == SHARP_AT
            (base if sharp else blurred).save(folder / name)
            if sharp:
                planted.append(name)
            index += 1

    return folder, planted


def test_without_grouping_every_frame_is_picked(frames):
    folder, _ = frames
    assert len(pick_frames(folder)) == RUNS * PER_RUN


def test_unique_collapses_each_run_to_one_frame(frames):
    folder, _ = frames
    picks = pick_frames(folder, unique=True)

    assert len(picks) == RUNS
    assert all(item.group_size == PER_RUN for item in picks)
    assert [item.group for item in picks] == list(range(RUNS))


def test_sharpest_finds_the_one_frame_in_focus(frames):
    folder, planted = frames
    picks = pick_frames(folder, unique=True, pick="sharpest")

    assert [item.path.name for item in picks] == planted


def test_pick_first_and_middle_land_where_they_say(frames):
    folder, _ = frames
    first = pick_frames(folder, unique=True, pick="first")
    middle = pick_frames(folder, unique=True, pick="middle")

    assert first[0].index == 0
    assert middle[0].index == PER_RUN // 2


def test_compare_modes_all_see_the_same_five_shots(frames):
    folder, _ = frames
    for compare in ("last", "first", "all"):
        picks = pick_frames(folder, unique=True, compare=compare)
        assert len(picks) == RUNS, compare


def test_compare_all_drops_a_shot_that_comes_back(tmp_path):
    folder = tmp_path / "repeat"
    folder.mkdir()
    for index, seed in enumerate([0, 0, 1, 1, 0, 0]):
        scene(seed).save(folder / f"frame_{index:06d}.png")

    assert len(pick_frames(folder, unique=True, compare="last")) == 3
    assert len(pick_frames(folder, unique=True, compare="all")) == 2


def test_scenes_cuts_on_a_new_shot(tmp_path):
    """Three shots, four frames each, the light shifting a little within one.

    The point of a histogram cut is that it ignores what happens inside a shot
    and fires on the change between them, so the fixture has to hold both.
    """
    folder = tmp_path / "shots"
    folder.mkdir()
    index = 0
    for shot in range(3):
        base = scene(shot)
        for step in range(4):
            brighter = base.point(lambda value, step=step: min(255, value + step * 2))
            brighter.save(folder / f"frame_{index:06d}.png")
            index += 1

    assert len(pick_frames(folder, scenes=True)) == 3


def test_every_thins_before_anything_else(frames):
    folder, _ = frames
    picks = pick_frames(folder, every=3)
    assert len(picks) == RUNS * PER_RUN // 3
    # Each keeps its position in the folder, not its place in the thinned list.
    assert [p.index for p in picks] == list(range(0, RUNS * PER_RUN, 3))


def test_min_sharpness_drops_the_blurred_frames(frames):
    folder, planted = frames
    sharp = pick_frames(folder, pick="sharpest")[SHARP_AT].stats.sharpness
    blurred = pick_frames(folder)[0].stats.sharpness

    picks = pick_frames(folder, min_sharpness=(sharp + blurred) / 2)

    assert [item.path.name for item in picks] == planted


def test_max_spreads_across_the_folder(frames):
    folder, _ = frames
    picks = pick_frames(folder, unique=True, max_frames=3)

    assert [item.group for item in picks] == [0, 2, 4]


def test_rejects_nonsense_settings(frames):
    folder, _ = frames
    with pytest.raises(ValueError, match="threshold"):
        pick_frames(folder, unique=True, threshold=99)
    with pytest.raises(ValueError, match="compare"):
        pick_frames(folder, compare="sideways")


def test_write_picks_copies_the_frames_and_a_manifest(frames, tmp_path):
    folder, planted = frames
    output = tmp_path / "picked"

    manifest = write_picks(folder, output, unique=True, pick="sharpest")

    assert manifest["frames_scanned"] == RUNS * PER_RUN
    assert manifest["frames_picked"] == RUNS
    assert manifest["settings"]["pick"] == "sharpest"
    assert [entry["file"] for entry in manifest["frames"]] == planted
    assert sorted(p.name for p in output.iterdir()) == sorted([*planted, "manifest.json"])

    written = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert written == manifest
    assert len(written["frames"][0]["hash"]) == 16


def test_manifest_separates_what_was_found_from_what_was_read(frames, tmp_path):
    folder, _ = frames
    manifest = write_picks(folder, tmp_path / "strided", every=3, dry_run=True)

    assert manifest["source"]["frames_found"] == RUNS * PER_RUN
    assert manifest["frames_scanned"] == RUNS * PER_RUN // 3


def test_grouping_on_measured_frames_matches_the_pipeline(frames):
    """The picker page regroups from stats it already holds, so its runs have
    to be the ones a full pick over the folder would produce."""
    folder, _ = frames
    paths = sorted(folder.iterdir())
    stats = [stats_for(path, index) for index, path in enumerate(paths)]

    runs = group_frames(stats, HashDistance())

    assert len(runs) == RUNS
    assert all(len(run) == PER_RUN for run in runs)
    assert [run[0].index for run in runs] == [run * PER_RUN for run in range(RUNS)]


def test_representative_hands_back_the_sharpest_frame_of_a_run(frames):
    folder, planted = frames
    paths = sorted(folder.iterdir())
    stats = [stats_for(path, index) for index, path in enumerate(paths)]
    runs = group_frames(stats, HashDistance())

    kept = [representative(run, "sharpest").path.name for run in runs]

    assert kept == planted


def test_write_selected_records_the_choice_as_given(frames, tmp_path):
    """A hand-picked manifest says how the choice was made, in its own words."""
    folder, _ = frames
    output = tmp_path / "by-hand"
    picks = pick_frames(folder, unique=True, pick="sharpest")

    manifest = write_selected(
        folder,
        output,
        picks,
        settings={"mode": "manual", "suggestions": {"unique": None, "pick": "first"}},
        frames_found=RUNS * PER_RUN,
    )

    assert manifest["settings"]["mode"] == "manual"
    assert manifest["frames_picked"] == RUNS
    assert sorted(p.name for p in output.iterdir()) == [
        *(entry["file"] for entry in manifest["frames"]),
        "manifest.json",
    ]


def test_dry_run_reports_without_writing(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "nothing"

    manifest = write_picks(folder, output, unique=True, dry_run=True)

    assert manifest["frames_picked"] == RUNS
    assert not output.exists()


def run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "frame_picker", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_picks_and_reports(frames, tmp_path):
    folder, _ = frames
    result = run_cli(str(folder), "--unique", "--pick", "sharpest", cwd=tmp_path)

    assert result.returncode == 0
    assert f"{RUNS} of {RUNS * PER_RUN} frames" in result.stderr
    assert (tmp_path / "picked" / folder.name / "manifest.json").is_file()


def test_cli_refuses_a_non_empty_output(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "taken"
    output.mkdir()
    (output / "already.png").write_bytes(b"")

    result = run_cli(str(folder), "-o", str(output), cwd=tmp_path)

    assert result.returncode == 2
    assert "--force" in result.stderr


def test_recursive_has_no_short_form_since_sprite_packer_owns_r(frames, tmp_path):
    folder, _ = frames
    assert run_cli(str(folder), "-r", "--dry-run", cwd=tmp_path).returncode == 2
    assert run_cli(str(folder), "--recursive", "--dry-run", cwd=tmp_path).returncode == 0


def test_cli_rejects_a_missing_folder(tmp_path):
    result = run_cli(str(tmp_path / "gone"), cwd=tmp_path)

    assert result.returncode == 2
    assert "no such directory" in result.stderr


def test_cli_rejects_a_silly_threshold(frames, tmp_path):
    folder, _ = frames
    result = run_cli(str(folder), "-t", "99", cwd=tmp_path)

    assert result.returncode == 2
    assert "--threshold" in result.stderr


def test_the_manifest_names_its_source_from_its_own_folder_with_lf(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "picked" / "capture"

    write_picks(folder, output)

    raw = (output / "manifest.json").read_bytes()
    assert b"\r\n" not in raw and b"\\\\" not in raw
    written = json.loads(raw)
    seen = Path(os.path.relpath(folder, output)).as_posix()
    assert written["source"]["folder"] == seen
    first = written["frames"][0]
    assert first["source"] == f"{seen}/{first['file']}"


def test_force_replaces_the_frames_of_the_pick_before_and_nothing_else(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "again"
    assert run_cli(str(folder), "--every", "2", "-o", str(output), cwd=tmp_path).returncode == 0
    (output / "mine.png").write_bytes(b"mine")

    dry = run_cli(
        str(folder), "--every", "5", "-o", str(output), "--force", "--dry-run", cwd=tmp_path
    )
    assert "of the last run would be taken out of" in dry.stderr
    result = run_cli(str(folder), "--every", "5", "-o", str(output), "--force", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert "of the last run taken out of" in result.stderr
    assert "1 other picture is in" in result.stderr
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    picked = [entry["file"] for entry in manifest["frames"]]
    assert 0 < len(picked) < RUNS * PER_RUN / 2
    assert sorted(p.name for p in output.iterdir()) == sorted(
        [*picked, "manifest.json", "mine.png"]
    )


def test_a_pick_into_the_folder_it_reads_is_refused_and_touches_nothing(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "in-place"
    write_picks(folder, output)
    before = sorted(p.name for p in output.iterdir())

    # Nothing is sharp enough to be kept, so every frame would go.
    with pytest.raises(ValueError, match="cannot be written into the folder they are read from"):
        write_picks(output, output, min_sharpness=1e9, replace=True)
    for args in ((output, "-o", output), (tmp_path, "--recursive", "-o", output)):
        for more in ((), ("--force",)):
            result = run_cli(*map(str, args), *more, cwd=tmp_path)
            assert result.returncode == 2 and "they are read from" in result.stderr

    assert sorted(p.name for p in output.iterdir()) == before


def test_another_tools_manifest_is_never_written_over(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "exp"
    output.mkdir()
    (output / "manifest.json").write_text('{"images": [{"file": "r.png", "seed": 7}]}')
    result = run_cli(str(folder), "-o", str(output), "--force", cwd=tmp_path)
    assert result.returncode == 2 and "is not one this command wrote" in result.stderr
    assert [p.name for p in output.iterdir()] == ["manifest.json"]
    assert "seed" in (output / "manifest.json").read_text()


def test_replacing_leaves_what_another_tool_s_manifest_lists(frames, tmp_path):
    folder, _ = frames
    output = tmp_path / "extracted"
    output.mkdir()
    (output / "frame_0.png").write_bytes(b"extracted")
    (output / "manifest.json").write_text(
        json.dumps({"frames_extracted": 1, "frames": [{"file": "frame_0.png"}]})
    )

    write_picks(folder, output, every=5, replace=True)

    assert (output / "frame_0.png").read_bytes() == b"extracted"
