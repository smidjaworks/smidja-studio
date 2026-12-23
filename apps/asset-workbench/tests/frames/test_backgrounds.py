"""Busy backgrounds: renders whose border is not one flat colour."""

from __future__ import annotations

import os

import pytest
from conftest import get_json, render
from PIL import Image, ImageDraw

from asset_workbench.backdrops import is_key_colour
from asset_workbench.features.make import backgrounds
from asset_workbench.features.make.backgrounds import BackgroundCheck, check_file


def flat(path, colour=(250, 250, 250)):
    image = Image.new("RGB", (512, 512), colour)
    ImageDraw.Draw(image).ellipse((180, 120, 330, 400), fill=(160, 90, 50))
    image.save(path)
    return path


def busy(path):
    image = Image.new("RGB", (512, 512), (250, 250, 250))
    ImageDraw.Draw(image).rectangle((0, 300, 511, 511), fill=(60, 120, 40))  # grass to the edges
    image.save(path)
    return path


def test_a_flat_border_is_not_busy_and_says_its_colour(tmp_path):
    found = check_file(flat(tmp_path / "a.png"))
    assert found["busy"] is False and found["off"] < 0.05
    assert found["colour"] == "#fafafa"


def test_scenery_running_off_the_edge_is_busy(tmp_path):
    found = check_file(busy(tmp_path / "b.png"))
    assert found["busy"] is True and found["off"] > 0.25


def shaded(path, colour, edge):
    """A flat background whose bottom edge and half the right one the model shaded."""
    image = Image.new("RGB", (512, 512), colour)
    draw = ImageDraw.Draw(image)
    draw.rectangle((496, 256, 511, 511), fill=edge)
    draw.rectangle((0, 496, 511, 511), fill=edge)
    image.save(path)
    return path


def test_a_shaded_magenta_is_not_busy_but_a_grey_shaded_as_much_is(tmp_path):
    magenta = check_file(shaded(tmp_path / "m.png", (254, 51, 229), (227, 83, 215)))
    grey = check_file(shaded(tmp_path / "g.png", (200, 200, 200), (173, 168, 186)))
    assert magenta["busy"] is False and magenta["colour"] == "#fe33e5"
    assert grey["busy"] is True


def test_scenery_on_a_magenta_is_still_busy(tmp_path):
    assert check_file(shaded(tmp_path / "s.png", (254, 51, 229), (60, 120, 40)))["busy"] is True


@pytest.mark.parametrize(
    ("rgb", "is_key"),
    [
        ((254, 51, 229), True),  # what Qwen Image painted for "magenta"
        ((254, 77, 178), True),
        ((59, 205, 60), True),  # and for "green"
        ((255, 0, 255), True),
        ((90, 30, 160), False),  # a purple
        ((220, 30, 40), False),
        ((250, 200, 230), False),  # a pale pink
        ((250, 250, 250), False),
    ],
)
def test_which_colours_are_made_to_be_keyed(rgb, is_key):
    assert is_key_colour(rgb) is is_key


def test_each_render_is_looked_at_once_per_version_and_clips_are_left_out(tmp_path, monkeypatch):
    a, b = flat(tmp_path / "a.png"), busy(tmp_path / "b.png")
    calls = []
    real = backgrounds.check_file
    monkeypatch.setattr(backgrounds, "check_file", lambda path: calls.append(path) or real(path))
    check = BackgroundCheck()
    images = [
        {"id": "a", "file": str(a)},
        {"id": "b", "file": str(b), "media": "image"},
        {"id": "c", "file": str(tmp_path / "clip.mp4"), "media": "video"},
        {"id": "d", "file": str(tmp_path / "gone.png")},
    ]
    found = check.check(images)
    assert set(found) == {"a", "b"} and found["b"]["busy"] is True
    check.check(images)
    assert len(calls) == 2  # held

    stat = os.stat(a)
    os.utime(a, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10_000_000))
    check.check(images)
    assert len(calls) == 3  # the file changed, so it is looked at again


def test_the_route_answers_each_render_s_border_by_its_id(workbench):
    ids = [image["id"] for image in render(workbench)]

    found = get_json(workbench.base, "/generate/backgrounds.json")["backgrounds"]

    assert set(found) == set(ids)
    assert all(set(border) == {"off", "colour", "busy", "missed"} for border in found.values())
