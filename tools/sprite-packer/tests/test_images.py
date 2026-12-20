import pytest
from PIL import Image

from sprite_packer.images import (
    find_images,
    load,
    natural_key,
    sort_paths,
    trim_transparent,
)


def test_natural_order_puts_frame_9_before_frame_10():
    names = ["frame_10.png", "frame_9.png", "frame_1.png"]
    assert sorted(names, key=natural_key) == [
        "frame_1.png",
        "frame_9.png",
        "frame_10.png",
    ]


def test_find_images_skips_non_images(tmp_path):
    for name in ["b.png", "a.PNG", "notes.txt", "sheet.psd"]:
        (tmp_path / name).write_bytes(b"")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.png").write_bytes(b"")

    assert [p.name for p in find_images(tmp_path)] == ["a.PNG", "b.png"]
    assert [p.name for p in find_images(tmp_path, recursive=True)] == [
        "a.PNG",
        "b.png",
        "c.png",
    ]


def test_find_images_rejects_a_missing_folder(tmp_path):
    with pytest.raises(NotADirectoryError):
        find_images(tmp_path / "nope")


def test_sort_none_keeps_the_order_it_was_given(tmp_path):
    paths = [tmp_path / "z.png", tmp_path / "a.png"]
    assert sort_paths(paths, "none") == paths


def test_unknown_sort_is_refused():
    with pytest.raises(ValueError):
        sort_paths([], "vibes")


# --- trimming --------------------------------------------------------------


def sprite_in_canvas(canvas=32, box=(4, 6, 14, 16), color=(255, 0, 0, 255)):
    """An opaque rectangle floating in a transparent canvas."""
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    image.paste(color, box)
    return image


def test_trim_crops_to_the_opaque_pixels_and_reports_the_offset():
    trimmed, offset = trim_transparent(sprite_in_canvas())

    assert trimmed.size == (10, 10)
    assert offset == (4, 6)


def test_trim_ignores_colour_and_looks_only_at_alpha():
    # A transparent *white* border around opaque black art. Judged by colour
    # the border is the visible part and the art is the empty part, so a
    # whole-pixel bounding box crops nothing.
    image = Image.new("RGBA", (32, 32), (255, 255, 255, 0))
    image.paste((0, 0, 0, 255), (8, 8, 16, 16))

    assert image.getbbox(alpha_only=False) == (0, 0, 32, 32)
    trimmed, offset = trim_transparent(image)
    assert trimmed.size == (8, 8)
    assert offset == (8, 8)


def test_a_fully_transparent_image_survives_as_a_placeholder():
    trimmed, offset = trim_transparent(Image.new("RGBA", (16, 16), (0, 0, 0, 0)))

    assert trimmed.size == (1, 1)
    assert offset == (0, 0)


def test_load_converts_to_rgba_and_records_the_source_size(tmp_path):
    path = tmp_path / "flat.jpg"
    Image.new("RGB", (20, 10), (10, 20, 30)).save(path)

    source = load(path)

    assert source.image.mode == "RGBA"
    assert source.size == source.source_size == (20, 10)
    assert not source.trimmed
    assert source.name == "flat"


def test_load_with_trim_records_what_was_cropped(tmp_path):
    path = tmp_path / "a.png"
    sprite_in_canvas().save(path)

    source = load(path, trim=True)

    assert source.source_size == (32, 32)
    assert source.size == (10, 10)
    assert source.offset == (4, 6)
    assert source.trimmed


def test_trimming_an_opaque_image_changes_nothing(tmp_path):
    path = tmp_path / "opaque.png"
    Image.new("RGBA", (16, 16), (1, 2, 3, 255)).save(path)

    source = load(path, trim=True)

    assert source.size == (16, 16)
    assert not source.trimmed


def test_natural_key_breaks_a_case_tie_on_the_exact_name():
    # Names that differ only by case keep one order on every system and file system.
    names = ["walk_2.png", "walk_1.png", "Walk_1.png"]
    want = ["Walk_1.png", "walk_1.png", "walk_2.png"]
    assert sorted(names, key=natural_key) == want
    assert sorted(["Walk_1.png", "walk_2.png", "walk_1.png"], key=natural_key) == want
