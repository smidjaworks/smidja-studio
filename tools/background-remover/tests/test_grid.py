import numpy as np
import pytest
from PIL import Image, ImageFilter

from background_remover.grid import Grid, detect_grid, from_cells, grid_of_size, to_cells

PALETTE = [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)]


def pixel_art(cells=24):
    """A small sprite as it is drawn, one pixel per art pixel, on white: shaded
    the way real pixel art is, so its edges fall on many block boundaries."""
    art = np.full((cells, cells, 4), 255, dtype=np.uint8)
    for y in range(4, cells - 4):
        for x in range(5, cells - 5):
            art[y, x] = PALETTE[(x * 7 + y * 3) % 3]
    return art


def as_render(art, cell=8, blur=1.2, noise=6, shift=(0, 0)):
    """``art`` as an image model paints it: blocks of ``cell``, blurred and grainy."""
    size = (art.shape[1] * cell, art.shape[0] * cell)
    big = Image.fromarray(art).resize(size, Image.Resampling.NEAREST)
    soft = np.array(big.filter(ImageFilter.GaussianBlur(blur))).astype(np.int16)
    grain = np.random.default_rng(0).integers(-noise, noise + 1, soft[..., :3].shape)
    soft[..., :3] += grain
    return np.roll(soft.clip(0, 255).astype(np.uint8), shift, axis=(0, 1))


def test_an_eight_pixel_grid_is_found_under_blur_and_grain():
    assert detect_grid(as_render(pixel_art())) == Grid(8, 0, 0)


def test_the_phase_of_an_offset_grid_is_found():
    found = detect_grid(as_render(pixel_art(), shift=(3, 5)))

    assert found == Grid(8, 5, 3)


def test_a_larger_cell_is_not_mistaken_for_its_half():
    assert detect_grid(as_render(pixel_art(), cell=16, blur=1.5)).cell == 16


def test_a_smooth_gradient_has_no_grid():
    y, x = np.mgrid[0:256, 0:256]
    gradient = np.stack([x, y, (x + y) // 2, np.full_like(x, 255)], -1).astype(np.uint8)

    assert detect_grid(gradient) is None


def test_a_flat_picture_has_no_grid():
    assert detect_grid(np.full((64, 64, 4), 200, dtype=np.uint8)) is None


def test_a_named_size_finds_its_start_and_a_flat_picture_starts_at_the_corner():
    assert grid_of_size(as_render(pixel_art(), shift=(3, 5)), 8) == Grid(8, 5, 3)
    assert grid_of_size(np.full((64, 64, 4), 200, dtype=np.uint8), 8) == Grid(8, 0, 0)
    assert grid_of_size(np.full((1, 1, 4), 200, dtype=np.uint8), 8) == Grid(8, 0, 0)


def test_snapping_a_render_recovers_the_art_it_was_painted_from():
    art = pixel_art()

    cells = to_cells(as_render(art), Grid(8))

    assert cells.shape == art.shape
    # Within the grain painted on (±6) and the bin it was averaged over.
    assert np.abs(cells.astype(int) - art.astype(int)).max() <= 10


def test_a_clean_grid_round_trips_exactly():
    art = pixel_art()
    big = np.array(Image.fromarray(art).resize((192, 192), Image.Resampling.NEAREST))

    assert np.array_equal(from_cells(to_cells(big, Grid(8)), Grid(8), (192, 192)), big)


def test_an_offset_grid_keeps_its_partial_cells_at_the_edges():
    render = as_render(pixel_art(), shift=(3, 5), blur=0, noise=0)
    grid = Grid(8, 5, 3)

    cells = to_cells(render, grid)

    # 192 pixels from x0=5 is a 5-pixel cell, 23 whole ones, and a 3-pixel one.
    assert cells.shape[:2] == (25, 25)
    assert np.array_equal(from_cells(cells, grid, (192, 192)), render)


def test_a_grid_origin_is_kept_inside_its_first_cell():
    assert Grid(8, 13, -1) == Grid(8, 5, 7)


def test_a_cell_smaller_than_one_pixel_is_refused():
    with pytest.raises(ValueError):
        Grid(0)
