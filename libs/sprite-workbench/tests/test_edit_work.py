"""Edit's hand work kept on disk: what a reload picks up, and why a save can no longer undo it."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import work
from sprite_workbench.edit import EditStage
from sprite_workbench.outputs import images_in

from test_edit import FRAMES, SIZE, data_url, drawn


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "picked"
    folder.mkdir()
    for index in range(FRAMES):
        drawn(index).save(folder / f"frame_{index:06d}.png")
    return folder


@pytest.fixture()
def stage(frames: Path, tmp_path: Path) -> EditStage:
    return EditStage(frames, output=tmp_path / "out" / "cutouts" / "picked", force=True)


def erased() -> str:
    """A mask that takes the whole top-left quarter away."""
    mask = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    mask.paste((255, 255, 255, 0), (0, 0, SIZE // 2, SIZE // 2))
    return data_url(mask)


def cutout(stage: EditStage, index: int) -> Image.Image:
    with Image.open(stage.output / stage.paths[index].name) as opened:
        return opened.convert("RGBA")


def test_kept_work_comes_back_by_frame(stage):
    stage.keep_work({1: {"key": None, "mask": erased(), "paint": None}})

    found = stage.work()

    assert list(found["frames"]) == [1]
    assert found["frames"][1] == {"source": None, "layers": [{"id": "mask", "kind": "mask", "png": erased()}]}
    assert found["set_aside"] == []
    assert found["behind"] is True and found["cutouts"] is False


def test_none_takes_a_frames_work_away(stage):
    stage.keep_work({1: {"mask": erased()}, 2: {"mask": erased()}})
    stage.keep_work({1: None})

    assert list(stage.work()["frames"]) == [2]


def test_bad_work_is_refused_before_anything_is_kept(stage):
    with pytest.raises(ValueError, match="mask for frame 0"):
        stage.keep_work({1: {"mask": erased()}, 0: {"mask": "data:image/png;base64,@@@"}})
    with pytest.raises(ValueError, match="no frame 9"):
        stage.keep_work({9: {"mask": erased()}})
    assert stage.work()["frames"] == {}


def test_a_second_save_with_nothing_sent_keeps_the_first_saves_work(stage):
    """The bug of 2026-10-25: a reopened page sent no work, and the save wrote the sources back."""
    stage.save({0: {"mask": erased()}})
    assert cutout(stage, 0).getpixel((0, 0))[3] == 0

    stage.save({})

    assert cutout(stage, 0).getpixel((0, 0))[3] == 0
    assert stage.work()["behind"] is False


def test_a_save_carries_work_kept_but_not_sent(stage):
    stage.keep_work({2: {"mask": erased()}})

    summary = stage.save({0: {"mask": erased()}})

    assert summary["edited"] == 2
    assert cutout(stage, 2).getpixel((0, 0))[3] == 0


def test_a_new_set_is_made_with_the_kept_work(stage):
    stage.keep_work({3: {"mask": erased()}})

    images, _ = stage.composed_set({})

    assert images[3].getpixel((0, 0))[3] == 0
    assert images[0].getpixel((0, 0))[3] == 255


def test_a_save_copies_the_cutouts_it_replaces(stage):
    stage.save({0: {"mask": erased()}})
    stage.keep_work({0: None})

    stage.save({})

    previous = stage.output / ".previous" / stage.paths[0].name
    with Image.open(previous) as opened:
        assert opened.convert("RGBA").getpixel((0, 0))[3] == 0
    assert cutout(stage, 0).getpixel((0, 0))[3] == 255


def test_work_on_a_frame_that_changed_is_set_aside(stage):
    stage.keep_work({1: {"mask": erased()}})
    drawn(9).save(stage.paths[1])

    found = stage.work()
    assert found["frames"] == {}
    assert found["set_aside"] == [stage.paths[1].stem]
    # New work on the changed frame moves the old aside instead of writing over it.
    stage.keep_work({1: {"mask": erased()}})
    assert list(stage.work()["frames"]) == [1]
    assert len(list((work.folder(stage.output) / work.ASIDE).iterdir())) == 1


def test_kept_work_alone_does_not_make_the_folder_count_as_saved(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "cutouts", force=False)
    stage.keep_work({0: {"mask": erased()}})

    stage.save({})  # not refused: there are no cutouts yet to replace

    with pytest.raises(FileExistsError):
        stage.save({})


def test_the_cutouts_read_as_images_without_the_work(stage):
    stage.keep_work({0: {"mask": erased()}})
    stage.save({})
    stage.save({})

    assert len(images_in(stage.output)) == FRAMES


def test_a_file_kept_before_the_stack_reads_back_as_one(stage):
    """Work kept in the first format (file v1: key, mask, paint) comes back as a stack."""
    import json

    from sprite_workbench.work import folder, stamp

    folder(stage.output).mkdir(parents=True)
    file = folder(stage.output) / f"{stage.paths[0].stem}.json"
    file.write_text(json.dumps({"v": 1, "source": stamp(stage.paths[0]), "key": None, "mask": erased(), "paint": None}))

    assert stage.work()["frames"][0] == {"source": None, "layers": [{"id": "mask", "kind": "mask", "png": erased()}]}
    stage.save({})
    assert cutout(stage, 0).getpixel((0, 0))[3] == 0
