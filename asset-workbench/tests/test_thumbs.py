import io

from PIL import Image

from asset_workbench.thumbs import flatten_over_white, jpeg_thumbnail, thumbnail_of_file


def test_transparency_is_flattened_over_white():
    transparent = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
    flat = flatten_over_white(transparent)
    assert flat.mode == "RGB"
    assert flat.getpixel((0, 0)) == (255, 255, 255)


def test_a_thumbnail_keeps_its_aspect_and_is_a_jpeg():
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    data = jpeg_thumbnail(image, 50)
    assert data[:2] == b"\xff\xd8"  # JPEG magic
    assert Image.open(io.BytesIO(data)).size == (50, 25)


def test_thumbnail_of_file_reads_an_image_off_disk(tmp_path):
    path = tmp_path / "a.png"
    Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(path)
    data = thumbnail_of_file(path, 32)
    assert data[:2] == b"\xff\xd8"
