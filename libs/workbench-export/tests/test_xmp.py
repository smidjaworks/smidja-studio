"""Values kept in a picture as XMP, over pictures made by hand (no picture library here)."""

import struct
import zlib

import pytest

from workbench_export import Namespace, read_xmp, with_xmp

SPACE = Namespace("forge", "https://example.com/forge/")
VALUES = {"game": "a1b2", "kind": "sheet"}


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _png(*extra: bytes) -> bytes:
    head = _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
    pixels = _chunk(b"IDAT", zlib.compress(b"\x00\x7f"))
    return b"\x89PNG\r\n\x1a\n" + head + b"".join(extra) + pixels + _chunk(b"IEND", b"")


JFIF = b"\xff\xe0" + struct.pack(">H", 7) + b"JFIF\x00"
JPG = b"\xff\xd8" + JFIF + b"\xff\xda\x00\x02pixels\xff\xd9"


def _webp(kind: bytes = b"VP8L") -> bytes:
    # 5 by 3 with alpha: each size less one, in 14 bits.
    lossless = b"\x2f" + struct.pack("<I", 4 | 2 << 14 | 1 << 28)
    lossy = b"\x00\x00\x00\x9d\x01\x2a" + struct.pack("<HH", 5, 3)
    body = lossless if kind == b"VP8L" else lossy
    chunk = kind + struct.pack("<I", len(body)) + body + b"\x00" * (len(body) % 2)
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


@pytest.mark.parametrize("picture", [_png(), JPG, _webp(), _webp(b"VP8 ")])
def test_a_picture_carries_its_values_and_writing_them_again_changes_nothing(picture):
    once = with_xmp(picture, SPACE, VALUES)

    assert read_xmp(picture, SPACE) == {} and read_xmp(once, SPACE) == VALUES
    assert with_xmp(once, SPACE, VALUES) == once
    assert read_xmp(with_xmp(once, SPACE, {"game": "c3"}), SPACE) == {"game": "c3"}


def test_the_pixels_stay_byte_for_byte():
    assert _chunk(b"IDAT", zlib.compress(b"\x00\x7f")) in with_xmp(_png(), SPACE, VALUES)
    marked = with_xmp(JPG, SPACE, VALUES)
    assert marked.startswith(b"\xff\xd8" + JFIF) and marked.endswith(
        b"\xff\xda\x00\x02pixels\xff\xd9"
    )


def test_a_plain_webp_gets_the_header_that_says_its_size_alpha_and_xmp():
    marked = with_xmp(_webp(), SPACE, VALUES)

    assert marked[12:16] == b"VP8X" and marked[20] == 0x10 | 0x04
    assert marked[24:30] == b"\x04\x00\x00\x02\x00\x00"
    assert struct.unpack("<I", marked[4:8])[0] == len(marked) - 8


def test_xmp_the_picture_already_had_stays():
    theirs = (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="r">'
        '<rdf:Description dc:creator="Ada"/></rdf:RDF></x:xmpmeta>'
    )
    key = b"XML:com.adobe.xmp\x00"
    plain = _png(_chunk(b"iTXt", key + b"\x00\x00\x00\x00" + theirs.encode()))
    packed = _png(_chunk(b"iTXt", key + b"\x01\x00\x00\x00" + zlib.compress(theirs.encode())))

    for picture in (plain, packed):
        marked = with_xmp(picture, SPACE, VALUES)
        assert b'dc:creator="Ada"' in marked and marked.count(b"iTXt") == 1
        assert read_xmp(marked, SPACE) == VALUES


def test_values_an_editor_wrote_again_as_elements_are_read():
    text = "<rdf:RDF><forge:game>a&amp;b</forge:game></rdf:RDF>"
    picture = _png(_chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + text.encode()))
    assert read_xmp(picture, SPACE) == {"game": "a&b"}


def test_a_value_is_escaped():
    said = {"game": "<a & \"b\" 'c'>"}
    assert read_xmp(with_xmp(_png(), SPACE, said), SPACE) == said


@pytest.mark.parametrize(
    "data", [b"", b"GIF89a", _png()[:40], JPG[:8], b"\xff\xd8", _webp()[:18], b"RIFF\0\0\0\0WEBP"]
)
def test_a_file_it_cannot_mark_is_answered_as_it_was(data):
    assert with_xmp(data, SPACE, VALUES) == data and read_xmp(data, SPACE) == {}
