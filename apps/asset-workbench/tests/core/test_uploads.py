"""What each place takes of the files handed in (``uploads.py``, on workbench-files): the
registries agree with what the storage and the page say a picture and a sound are, the probes
are the app's readers, and a refusal is said in the caller's own code."""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path

import pytest
from conftest import PNG_1x1, wav_bytes
from PIL import Image

from asset_workbench import uploads
from asset_workbench.frameset import IMAGE_SUFFIXES
from asset_workbench.services.references import AUDIO_SUFFIXES, MAX_SOUND_BYTES
from asset_workbench.web.wire import MAX_UPLOAD_BYTES
from sprite_workbench.web.errors import Invalid
from workbench_files import Reason, Refused

STATIC = Path(uploads.__file__).parent / "ui" / "static"
IMPORT_MODEL = STATIC / "stages" / "assets" / "import_model.ts"
PICKER_DISK = STATIC / "shared" / "picker_disk.tsx"


def _picture(fmt: str) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (3, 2), (10, 120, 200)).save(out, fmt)
    return out.getvalue()


def _reason(registry, name: str, data: bytes) -> Reason:
    with pytest.raises(Refused) as caught:
        registry.check(name, data)
    return caught.value.reason


@pytest.mark.page
def test_the_registries_take_what_the_storage_keeps_and_the_page_offers():
    pictures = uploads.MEDIA.only(media="image")
    sounds = uploads.MEDIA.only(media="audio")

    assert uploads.SOUND_FILES.suffixes() == sounds.suffixes() == AUDIO_SUFFIXES
    assert set(pictures.suffixes()) <= IMAGE_SUFFIXES
    assert {kind.max_bytes for kind in pictures.kinds if pictures.allows(kind)} == {
        MAX_UPLOAD_BYTES
    }
    assert {kind.max_bytes for kind in uploads.SOUND_FILES.kinds} == {MAX_SOUND_BYTES}
    # The page says the same before it reads a file (stages/assets/import_model.ts; the picture's
    # limit is shared/picker_disk.tsx's, which generate's sources are held to as well).
    most = re.search(r"MAX_PICTURE_MB = (\d+);", PICKER_DISK.read_text(encoding="utf-8"))
    assert most
    page = IMPORT_MODEL.read_text(encoding="utf-8").replace("MAX_PICTURE_MB }", most[1] + " }")
    for media, registry in (("pictures", pictures), ("sounds", sounds)):
        row = re.search(rf'id: "{media}", suffixes: \[([^\]]*)\], maxMb: (\d+)', page)
        assert row, media
        assert tuple(re.findall(r'"(\.\w+)"', row.group(1))) == registry.suffixes()
        limits = {k.max_bytes for k in registry.kinds if registry.allows(k)}
        assert limits == {int(row.group(2)) * uploads.MB}


def test_a_picture_is_one_pillow_opens_and_a_sound_one_the_reader_reads():
    assert uploads.opens_as_picture(PNG_1x1) and not uploads.opens_as_picture(b"hello")
    assert uploads.MEDIA.check("fox.png", _picture("JPEG")).filename == "fox.jpg"
    assert uploads.MEDIA.check("jump.wav", wav_bytes()).kind.media == "audio"
    # They start as a picture and a sound do, and no reader gets further.
    assert _reason(uploads.MEDIA, "cut.png", PNG_1x1[:20]) is Reason.PROBE_FAILED
    cut_wav = b"RIFF$\x00\x00\x00WAVEfmt " + bytes(28)
    assert _reason(uploads.MEDIA, "cut.wav", cut_wav) is Reason.PROBE_FAILED
    assert _reason(uploads.SOUND_FILES, "fox.png", PNG_1x1) is Reason.NOT_ACCEPTED


def test_a_source_picture_is_whatever_pillow_opens():
    sources = uploads.SOURCE_PICTURES

    assert sources.check("fox.png", PNG_1x1).kind.id == "png"
    for fmt in ("BMP", "TIFF"):
        assert sources.check(f"fox.{fmt.lower()}", _picture(fmt)).kind.id == "picture"
    # Called a png and a bmp inside: still a picture to render from, as it always was.
    assert sources.check("fox.png", _picture("BMP")).filename == "fox.png"
    assert _reason(sources, "notes.png", b"notes") is Reason.PROBE_FAILED
    assert _reason(sources, "jump.wav", wav_bytes()) is Reason.PROBE_FAILED
    assert _reason(sources, "huge.png", bytes(MAX_UPLOAD_BYTES + 1)) is Reason.TOO_LARGE


def test_a_dropped_file_is_held_to_the_limit_and_asked_nothing_else():
    dropped = uploads.DROPPED_FILE

    assert dropped.check("notes.txt", b"notes").data == b"notes"
    assert dropped.check("fox.png", bytes(MAX_UPLOAD_BYTES)).kind.id == "file"
    assert _reason(dropped, "fox.png", bytes(MAX_UPLOAD_BYTES + 1)) is Reason.TOO_LARGE
    assert _reason(dropped, "fox.png", b"") is Reason.UNREADABLE


def test_read_hands_back_the_file_or_raises_what_the_caller_says():
    def said(refused: Refused) -> Invalid:
        return Invalid("source.unreadable", "the dropped file could not be read")

    data = base64.b64encode(PNG_1x1).decode()
    assert uploads.read(uploads.DROPPED_FILE, "fox.png", data, said).data == PNG_1x1
    with pytest.raises(Invalid) as caught:
        uploads.read(uploads.DROPPED_FILE, "fox.png", "not base64!", said)
    assert caught.value.body()["code"] == "source.unreadable"
    assert caught.value.__cause__ is None and caught.value.__suppress_context__
