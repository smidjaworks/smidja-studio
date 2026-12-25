import numpy as np
import pytest
from PIL import Image, ImageFilter

from sprite_packer.pixelsnap import (
    apply_palette,
    detect_grid,
    detect_pixel_size,
    shared_palette,
    snap,
    snap_frames,
)

PALETTE = [(20, 20, 20), (180, 110, 60), (240, 225, 200), (90, 140, 60)]


def art(seed: int = 0, size: int = 32) -> Image.Image:
    """True pixel art: a few colours on a transparent ground, one pixel each."""
    rng = np.random.default_rng(seed)
    pixels = np.zeros((size, size, 4), np.uint8)
    for y in range(2, size - 2):
        for x in range(3, size - 3):
            r, g, b = PALETTE[rng.integers(len(PALETTE))]
            pixels[y, x] = (r, g, b, 255)
    return Image.fromarray(pixels, "RGBA")


def painted(
    image: Image.Image, block: int, *, shift=(0, 0), noise: int = 6, seed: int = 1
) -> Image.Image:
    """``image`` as an image model paints it: blocks of ``block``, soft edges, noise."""
    big = image.resize((image.width * block, image.height * block), Image.Resampling.NEAREST)
    canvas = Image.new(
        "RGBA", (big.width + shift[0] + block, big.height + shift[1] + block), (0, 0, 0, 0)
    )
    canvas.alpha_composite(big, shift)
    soft = canvas.filter(ImageFilter.GaussianBlur(0.8))
    pixels = np.asarray(soft).astype(np.int16)
    rng = np.random.default_rng(seed)
    pixels[..., :3] += rng.integers(-noise, noise + 1, pixels[..., :3].shape).astype(np.int16)
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGBA")


@pytest.mark.parametrize("block", [4, 6, 8, 12])
def test_the_block_size_is_found_not_a_multiple_of_it(block):
    grid = detect_grid(painted(art(), block, shift=(3, 5)))
    assert grid.size == block
    assert grid.found


def test_an_image_with_no_grid_has_none():
    rng = np.random.default_rng(3)
    photo = Image.fromarray(rng.integers(0, 255, (96, 96, 4), dtype=np.uint8), "RGBA").filter(
        ImageFilter.GaussianBlur(2)
    )
    assert detect_grid(photo).size == 1
    assert detect_grid(Image.new("RGBA", (64, 64), (255, 0, 0, 255))).size == 1


def test_snapping_gives_back_the_art_at_its_true_size():
    original = art()
    snapped = snap(painted(original, 8, shift=(3, 5)), 8)
    # The partial blocks around the shifted art are dropped; the art is all there.
    found = np.asarray(snapped)
    want = np.asarray(original)
    n = original.width
    assert snapped.size[0] >= n and snapped.size[1] >= n
    matches = [
        (dx, dy)
        for dy in range(snapped.height - n + 1)
        for dx in range(snapped.width - n + 1)
        if np.abs(found[dy : dy + n, dx : dx + n].astype(int) - want.astype(int)).max() <= 12
    ]
    assert matches, "the snapped image should hold the original art, colour for colour"
    alphas = set(np.unique(found[..., 3]))
    assert alphas <= {0, 255}


def test_a_set_of_frames_agrees_on_one_size_and_shares_a_palette():
    frames = [painted(art(seed), 8, shift=(seed, 2 * seed), seed=seed) for seed in range(3)]
    assert detect_pixel_size(frames) == 8

    snapped, info = snap_frames(frames, colors=4)
    assert info["size"] == 8 and info["detected"] is True
    assert info["from"] == list(frames[0].size)
    assert info["to"] == list(snapped[0].size)
    assert 1 <= len(info["palette"]) <= 4
    used = set()
    for frame in snapped:
        pixels = np.asarray(frame)
        used |= {tuple(p[:3]) for p in pixels[pixels[..., 3] > 0]}
    assert {"#{:02x}{:02x}{:02x}".format(*c) for c in used} <= set(info["palette"])


def test_keep_size_scales_the_clean_pixels_back_up():
    frames = [painted(art(), 6)]
    snapped, info = snap_frames(frames, size=6, keep_size=True)
    assert info["detected"] is False
    assert snapped[0].width % 6 == 0
    pixels = np.asarray(snapped[0])
    # Every 6x6 block is one colour.
    blocks = pixels.reshape(pixels.shape[0] // 6, 6, pixels.shape[1] // 6, 6, 4)
    assert (blocks == blocks[:, :1, :, :1, :]).all()


def test_a_size_of_one_leaves_the_frames_as_they_were():
    frame = art()
    snapped, info = snap_frames([frame], size=1)
    assert info["size"] == 1
    assert np.array_equal(np.asarray(snapped[0]), np.asarray(frame))


def test_palette_reduction_on_its_own_and_bad_values():
    frame = art()
    palette = shared_palette([frame], 2)
    assert len(palette) <= 2
    reduced = apply_palette(frame, palette)
    pixels = np.asarray(reduced)
    assert {tuple(p[:3]) for p in pixels[pixels[..., 3] > 0]} <= set(palette)
    with pytest.raises(ValueError, match="colors"):
        shared_palette([frame], 0)
    with pytest.raises(ValueError, match="pixel size"):
        snap_frames([frame], size=0)


def test_a_palette_is_applied_to_big_frames_without_running_out_of_memory():
    big = art().resize((1024, 1024), Image.Resampling.NEAREST)
    palette = shared_palette([big], 256)
    reduced = apply_palette(big, palette)
    assert reduced.size == (1024, 1024)
    with pytest.raises(ValueError, match="empty"):
        apply_palette(big, [])


def _left_edge(frame: Image.Image) -> int:
    bounds = frame.getchannel("A").getbbox()
    assert bounds is not None
    return bounds[0]


def test_a_sprite_drifting_by_less_than_half_a_block_stays_on_its_art_pixel():
    big = art().resize((256, 256), Image.Resampling.NEAREST)
    frames = []
    for x in (32, 31, 32, 33):
        frame = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
        frame.alpha_composite(big, (x, 32))
        frames.append(frame)

    snapped, _ = snap_frames(frames, size=8)

    assert {frame.size for frame in snapped} == {(40, 40)}
    assert [_left_edge(frame) for frame in snapped] == [7, 7, 7, 7]  # 4 blocks in, art's own 3
    first = np.asarray(snapped[0])
    assert all(np.array_equal(np.asarray(frame), first) for frame in snapped[1:])


def test_a_frame_with_nothing_on_it_neither_votes_nor_changes_size():
    empty = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    drawn = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    drawn.paste((200, 40, 40, 255), (16, 16, 48, 48))

    snapped, _ = snap_frames([empty, empty, drawn], size=8)

    assert [frame.size for frame in snapped] == [(12, 12)] * 3
    assert snapped[2].getchannel("A").getbbox() == (2, 2, 6, 6)
