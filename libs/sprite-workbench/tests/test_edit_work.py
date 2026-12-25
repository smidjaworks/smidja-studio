"""Edit's hand work kept on disk: what a reload picks up, and why a save can no longer undo it."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from test_edit import FRAMES, SIZE, data_url, drawn

from sprite_workbench import work
from sprite_workbench.edit import EditStage
from sprite_workbench.outputs import images_in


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
    assert found["frames"][1] == {
        "source": None,
        "layers": [{"id": "mask", "kind": "mask", "png": erased()}],
    }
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


def test_a_save_replaces_the_cutouts_and_copies_nothing_aside(stage):
    # Every save is a version of its own, so the cutouts it replaces are not backed up here.
    stage.save({0: {"mask": erased()}})
    stage.keep_work({0: None})

    stage.save({})

    assert cutout(stage, 0).getpixel((0, 0))[3] == 255
    assert not (stage.output / ".previous").exists()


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


def test_a_file_kept_before_the_stack_is_set_aside_not_read(stage):
    """Work kept in the first format (file v1: key, mask, paint) is no longer read: it is named
    as set aside, as work on a changed frame is, and the save leaves the frame as it was."""
    import json

    from sprite_workbench.work import folder, stamp

    folder(stage.output).mkdir(parents=True)
    file = folder(stage.output) / f"{stage.paths[0].stem}.json"
    file.write_text(
        json.dumps(
            {"v": 1, "source": stamp(stage.paths[0]), "key": None, "mask": erased(), "paint": None}
        )
    )

    found = stage.work()
    assert found["frames"] == {} and found["set_aside"] == [stage.paths[0].stem]
    stage.save({})
    assert cutout(stage, 0).getpixel((0, 0))[3] == 255


def painted(colour=(0, 0, 255, 255)) -> str:
    """Paint over the whole top-left quarter."""
    paint = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    paint.paste(colour, (0, 0, SIZE // 2, SIZE // 2))
    return data_url(paint)


def layout(*slots, active=None) -> dict:
    return {
        "layers": [dict(zip(("id", "kind", "name", "visible", "opacity"), s)) for s in slots],
        "active": active,
    }


def test_the_layout_is_kept_and_given_back(stage):
    sent = layout(
        ("mask", "mask", "cut", True, 1),
        ("paint", "pixels", "paint", True, 1),
        ("shine", "pixels", "shine", False, 0.5),
        active="shine",
    )
    stage.keep_work({}, sent)

    assert stage.work()["layout"] == sent
    assert stage.layout()[2].visible is False and stage.layout()[2].opacity == 0.5


def test_a_save_lays_every_frame_out_by_the_layout(stage):
    """A hidden layer is not drawn, a deleted one is left out, and the order is the layout's."""
    blue, green = painted((0, 0, 255, 255)), painted((0, 255, 0, 255))
    stage.keep_work(
        {
            0: {
                "source": None,
                "layers": [
                    {"id": "paint", "kind": "pixels", "png": blue},
                    {"id": "shine", "kind": "pixels", "png": green},
                ],
            },
            1: {
                "source": None,
                "layers": [
                    {"id": "paint", "kind": "pixels", "png": blue},
                    {"id": "gone", "kind": "pixels", "png": green},
                ],
            },
        },
        layout(
            ("mask", "mask", "cut", True, 1),
            ("shine", "pixels", "shine", True, 1),
            ("paint", "pixels", "paint", True, 1),
        ),
    )

    stage.save({})
    # shine moved under paint: blue is on top.
    assert cutout(stage, 0).getpixel((0, 0)) == (0, 0, 255, 255)
    # "gone" is not in the layout: frame 1 is blue too.
    assert cutout(stage, 1).getpixel((0, 0)) == (0, 0, 255, 255)

    stage.keep_work(
        {},
        layout(
            ("mask", "mask", "cut", True, 1),
            ("shine", "pixels", "shine", True, 1),
            ("paint", "pixels", "paint", False, 1),
        ),
    )
    stage.save({})
    assert cutout(stage, 0).getpixel((0, 0)) == (0, 255, 0, 255)


def test_a_mask_over_paint_cuts_it_to_the_silhouette(stage):
    """A mask a frame has no pixels for is its source's alpha, as the page starts one."""
    stage.keep_work(
        {0: {"source": None, "layers": [{"id": "paint", "kind": "pixels", "png": painted()}]}},
        layout(("paint", "pixels", "paint", True, 1), ("mask", "mask", "cut", True, 1)),
    )
    stage.save({})
    # The original is opaque everywhere, so its alpha keeps the paint.
    assert cutout(stage, 0).getpixel((0, 0)) == (0, 0, 255, 255)


def test_a_bad_layout_is_refused_before_anything_is_kept(stage):
    with pytest.raises(ValueError, match="two layers called paint"):
        stage.keep_work(
            {}, layout(("paint", "pixels", "a", True, 1), ("paint", "pixels", "b", True, 1))
        )
    with pytest.raises(ValueError, match="name of paint"):
        stage.keep_work({}, layout(("paint", "pixels", "", True, 1)))
    with pytest.raises(ValueError, match="active layer"):
        stage.keep_work({}, layout(("paint", "pixels", "paint", True, 1), active="nope"))
    assert stage.work()["layout"] is None


def test_a_state_refused_for_now_is_not_written_back_without_its_stamps(stage, monkeypatch):
    stage.keep_work({1: {"mask": erased()}})
    work.saved(stage.output, stage.paths)
    before = work.state(stage.output)

    def refuse(path):
        raise PermissionError(13, "held", str(path))

    with monkeypatch.context() as held:
        held.setattr("workbench_fs.jsonfile.read_text_shared", refuse)
        with pytest.raises(PermissionError):
            work.keep_layout(stage.output, {"layers": []})

    assert before["frames"] is not None and work.state(stage.output) == before


def test_kept_work_is_measured_as_it_is_drawn(frames, stage):
    # Measured before the work was kept, a normalise once scaled the frame by its old height.
    def heights(asked: EditStage) -> list[int]:
        return [frame["height"] for frame in asked.size_survey({}, None)["frames"]]

    before = heights(stage)
    lower_half = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    lower_half.paste((255, 255, 255, 0), (0, 0, SIZE, SIZE // 2))
    stage.keep_work({0: {"key": {}, "mask": data_url(lower_half)}})

    images, _ = stage.composed_set(None, normalise={"target": 30})

    fresh = EditStage(frames, output=stage.output)
    expected, _ = fresh.composed_set(None, normalise={"target": 30})
    assert [image.tobytes() for image in images] == [image.tobytes() for image in expected]
    assert heights(stage) == heights(fresh)
    assert heights(stage)[0] != before[0]
