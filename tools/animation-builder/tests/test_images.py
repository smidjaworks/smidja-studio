"""Finding the frames and putting them in order."""

import pytest
from PIL import Image

from animation_builder.images import find_images, natural_key, sort_paths


@pytest.fixture
def folder(tmp_path):
    """Frames named without padding.

    The unpadded names are the point: natural sorting has to keep frame_2 ahead
    of frame_10, where plain lexicographic sorting would not.
    """
    for index in (1, 2, 10, 11):
        Image.new("RGBA", (4, 4)).save(tmp_path / f"frame_{index}.png")
    (tmp_path / "notes.txt").write_text("not a frame")
    return tmp_path


# --- order ----------------------------------------------------------------


def test_natural_order_reads_digits_as_numbers():
    assert natural_key("frame_2") < natural_key("frame_10")


def test_frames_come_back_in_natural_order(folder):
    assert [p.stem for p in find_images(folder)] == [
        "frame_1",
        "frame_2",
        "frame_10",
        "frame_11",
    ]


def test_name_order_is_the_plain_one(folder):
    assert [p.stem for p in find_images(folder, sort="name")] == [
        "frame_1",
        "frame_10",
        "frame_11",
        "frame_2",
    ]


def test_no_sorting_takes_the_folder_as_it_comes(folder):
    found = find_images(folder, sort="none")
    assert sorted(p.stem for p in found) == [
        "frame_1",
        "frame_10",
        "frame_11",
        "frame_2",
    ]


def test_an_unknown_sort_is_refused():
    with pytest.raises(ValueError, match="sort must be one of"):
        sort_paths([], "sideways")


# --- what counts as a frame -----------------------------------------------


def test_anything_that_is_not_an_image_is_skipped(folder):
    assert all(p.suffix == ".png" for p in find_images(folder))


def test_subfolders_are_left_alone_unless_asked_for(folder):
    nested = folder / "extra"
    nested.mkdir()
    Image.new("RGBA", (4, 4)).save(nested / "frame_3.png")

    assert len(find_images(folder)) == 4
    assert len(find_images(folder, recursive=True)) == 5


def test_a_missing_folder_is_an_error(tmp_path):
    with pytest.raises(NotADirectoryError, match="not a directory"):
        find_images(tmp_path / "nowhere")


def test_natural_key_breaks_a_case_tie_on_the_exact_name():
    # Names that differ only by case keep one order on every system and file system.
    names = ["walk_2.png", "walk_1.png", "Walk_1.png"]
    want = ["Walk_1.png", "walk_1.png", "walk_2.png"]
    assert sorted(names, key=natural_key) == want
    assert sorted(["Walk_1.png", "walk_2.png", "walk_1.png"], key=natural_key) == want
