"""Hashing, sharpness, the blur score and histogram distance."""

from __future__ import annotations

import pytest
from conftest import scene
from PIL import Image, ImageFilter

from frame_picker.metrics import (
    blur,
    dhash,
    hamming,
    hist_distance,
    histogram,
    sharpness,
    stats_for,
)

SIZE = 256


def test_the_same_picture_hashes_the_same():
    assert dhash(scene(1)) == dhash(scene(1))


def test_a_small_shift_stays_close_and_a_new_scene_does_not():
    original = scene(1)
    shifted = original.transform(
        original.size, Image.AFFINE, (1, 0, -2, 0, 1, -2), resample=Image.BILINEAR
    )

    near = hamming(dhash(original), dhash(shifted))
    far = hamming(dhash(original), dhash(scene(2)))

    assert near <= 5
    assert far >= 16


def test_blur_scores_lower_than_the_frame_it_came_from():
    sharp = scene(3)
    blurred = sharp.filter(ImageFilter.GaussianBlur(radius=4))

    assert sharpness(blurred) < sharpness(sharp)


def test_a_flat_frame_has_almost_no_sharpness():
    assert sharpness(Image.new("RGB", (SIZE, SIZE), (90, 90, 90))) == pytest.approx(0.0)


def test_histogram_distance_spans_zero_to_one():
    red = Image.new("RGB", (SIZE, SIZE), (255, 0, 0))
    blue = Image.new("RGB", (SIZE, SIZE), (0, 0, 255))

    assert hist_distance(histogram(red), histogram(red)) == pytest.approx(0.0)
    assert hist_distance(histogram(red), histogram(blue)) == pytest.approx(2 / 3)


def test_stats_for_reads_a_file(tmp_path):
    path = tmp_path / "frame_000001_t0.042s.png"
    scene(4).save(path)

    stats = stats_for(path, index=7)

    assert stats.index == 7
    assert stats.path == path
    assert stats.hash == dhash(scene(4))
    assert len(stats.hex) == 16
    assert stats.histogram.shape == (3, 64)


def test_the_blur_score_follows_blur_and_not_how_busy_the_picture_is():
    """Sharpness grows with the edges a picture holds; the blur score does not."""
    busy = scene(5)
    plain = scene(6).resize((4, 4)).resize((SIZE, SIZE), Image.NEAREST)
    smeared = busy.filter(ImageFilter.GaussianBlur(radius=4))

    assert sharpness(plain) < 0.5 * sharpness(busy)
    assert abs(blur(plain) - blur(busy)) < 0.03
    assert blur(smeared) > blur(busy) + 0.1
