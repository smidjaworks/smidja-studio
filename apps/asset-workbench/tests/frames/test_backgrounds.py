"""Busy backgrounds: renders whose border is not one flat colour."""

from __future__ import annotations

import os

from conftest import get_json, render
from PIL import Image, ImageDraw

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
