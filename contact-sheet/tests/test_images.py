from PIL import Image

from contact_sheet.images import find_images, natural_key


def test_natural_order_keeps_img_9_before_img_10(tmp_path):
    for n in (10, 9, 1):
        Image.new("RGB", (4, 4)).save(tmp_path / f"img_{n}.png")
    (tmp_path / "notes.txt").write_text("not an image")
    assert [p.name for p in find_images(tmp_path)] == ["img_1.png", "img_9.png", "img_10.png"]
    assert natural_key("a2") < natural_key("a10")
