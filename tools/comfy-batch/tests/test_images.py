from comfy_batch.images import media_of, output_name, save_image


def test_the_output_name_sorts_by_prompt_and_keeps_the_extension():
    assert output_name(0, 0, "ComfyUI_00001_.png") == "prompt-000_0.png"
    assert output_name(12, 3, "render.webp") == "prompt-012_3.webp"


def test_a_missing_extension_defaults_to_png():
    assert output_name(1, 0, "noext") == "prompt-001_0.png"


def test_save_image_writes_the_bytes_and_makes_the_folder(tmp_path):
    out = tmp_path / "renders"
    path = save_image(b"\x89PNG\r\n", out, "prompt-000_0.png")

    assert path == out / "prompt-000_0.png"
    assert path.read_bytes() == b"\x89PNG\r\n"


def test_media_of_tells_a_clip_and_a_track_from_a_picture():
    assert media_of("ComfyUI_00001_.png") == "image"
    assert media_of("wan_00001.MP4") == "video"
    assert media_of("clip.webm") == "video"
    assert media_of("song.flac") == "audio"
    # An animated GIF or WebP is shown like a picture, so it stays one.
    assert media_of("loop.gif") == "image"
    assert media_of("loop.webp") == "image"
