"""media.py is the one list of what a render can be; the page reads it from lib/media.json."""

from __future__ import annotations

from asset_workbench import gallery, media
from asset_workbench.catalog import library_query, tag_rules
from asset_workbench.services import comfy_service


def test_the_page_s_media_json_is_written_from_the_records():
    assert media.JSON_FILE.read_text(encoding="utf-8") == media.json_text(), (
        "lib/media.json is stale: "
        'uv run python -c "from asset_workbench import media; media.write()"'
    )


def test_every_list_of_kinds_is_drawn_from_the_records():
    assert comfy_service.KINDS == media.IDS == ("image", "video", "audio", "text")
    assert library_query.KINDS == tag_rules.KINDS == media.LIBRARY_KINDS
    assert media.LIBRARY_KINDS == ("still", "clip", "track", "sheet", "animation")


def test_a_kept_render_takes_its_library_kind_and_an_unknown_one_is_a_still(tmp_path):
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"")
    picture = tmp_path / "b.png"
    picture.write_bytes(b"")

    def kind(file, media_id):
        return gallery.make_entry({"media": media_id}, file, project_label="p")["kind"]

    assert kind(clip, "video") == "clip"
    assert kind(picture, None) == "still"
    assert kind(picture, "text") == "still"
    assert media.of_library("track") is media.AUDIO and media.of_library("sheet") is None
