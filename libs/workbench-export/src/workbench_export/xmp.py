"""A few named values kept inside a picture, as XMP: what a picture is, said by the file itself.

``with_xmp`` puts them in a png, jpg or webp and ``read_xmp`` reads them back. The pixels are not
decoded and no other byte of the picture changes. The values are attributes of one
``rdf:Description`` in the host's own namespace (:class:`Namespace`), so XMP a picture already
carries stays beside them, and writing them twice is the same as once: the same picture and values
give the same bytes, which a game folder's ledger relies on.

A file that is not one of the three, or is cut short, is answered as it was: a mark is never worth
an export. XMP written in a way ``</rdf:RDF>`` does not end cannot be added to, and is replaced.
"""

from __future__ import annotations

import re
import struct
import zlib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from html import escape, unescape

_PNG = b"\x89PNG\r\n\x1a\n"
_PNG_KEY = b"XML:com.adobe.xmp"
_JPEG_KEY = b"http://ns.adobe.com/xap/1.0/\x00"
# What one jpg segment holds, its two length bytes taken off.
_JPEG_ROOM = 0xFFFF - 2
_WEBP_XMP, _WEBP_ALPHA = 0x04, 0x10
_END = "</rdf:RDF>"
_PACKET = (
    '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
    '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    + _END
    + '</x:xmpmeta>\n<?xpacket end="w"?>'
)


@dataclass(frozen=True)
class Namespace:
    """Whose values they are: the ``prefix`` they are written with and the ``uri`` it stands for."""

    prefix: str
    uri: str


def with_xmp(data: bytes, space: Namespace, values: Mapping[str, str]) -> bytes:
    """The picture carrying ``values`` in ``space``, in place of any it carried there before."""
    try:
        packet = _merged(_packet_of(data), space, values)
        if data.startswith(_PNG):
            return _png_with(data, packet)
        if data.startswith(b"\xff\xd8"):
            return _jpeg_with(data, packet)
        if _is_webp(data):
            return _webp_with(data, packet)
    except (struct.error, IndexError, ValueError):
        pass
    return data


def read_xmp(data: bytes, space: Namespace) -> dict[str, str]:
    """The values the picture carries in ``space``; none for a file that carries none. Read as an
    editor may have written them again: attributes, or an element each."""
    try:
        packet = _packet_of(data)
    except (struct.error, IndexError, ValueError):
        return {}
    name = re.escape(space.prefix) + r":([\w-]+)"
    found = re.findall(rf"<{name}>([^<]*)</", packet)
    found += re.findall(rf"""\s{name}\s*=\s*"([^"]*)\"""", packet)
    found += re.findall(rf"""\s{name}\s*=\s*'([^']*)'""", packet)
    return {key: unescape(value) for key, value in found}


def _merged(packet: str, space: Namespace, values: Mapping[str, str]) -> str:
    """``packet`` (an empty one when there is none) with one description of ours, the last."""
    mine = rf'<rdf:Description rdf:about="" xmlns:{re.escape(space.prefix)}="[^>]*/>'
    kept = re.sub(mine, "", packet)
    if _END not in kept:
        kept = _PACKET
    said = "".join(f' {space.prefix}:{key}="{escape(value)}"' for key, value in values.items())
    ours = f'<rdf:Description rdf:about="" xmlns:{space.prefix}="{escape(space.uri)}"{said}/>'
    head, _, tail = kept.rpartition(_END)
    return head + ours + _END + tail


def _packet_of(data: bytes) -> str:
    """The XMP the picture carries, or ""."""
    held: bytes | None = None
    if data.startswith(_PNG):
        held = next((t for k, b in _png_chunks(data) if (t := _png_text(k, b)) is not None), None)
    elif data.startswith(b"\xff\xd8"):
        found = (b for _, b in _jpeg_segments(data)[0] if b.startswith(_JPEG_KEY))
        held = next((b[len(_JPEG_KEY) :] for b in found), None)
    elif _is_webp(data):
        held = next((b for k, b in _webp_chunks(data) if k == b"XMP "), None)
    return held.decode("utf-8", errors="replace") if held else ""


# ---- png ----


def _png_chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    at = len(_PNG)
    while at < len(data):
        (size,) = struct.unpack_from(">I", data, at)
        kind, body = data[at + 4 : at + 8], data[at + 8 : at + 8 + size]
        if len(body) != size:
            raise ValueError("a png cut short")
        yield kind, body
        at += 12 + size


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _png_text(kind: bytes, body: bytes) -> bytes | None:
    """An XMP chunk's text; None for any other chunk."""
    if kind != b"iTXt" or not body.startswith(_PNG_KEY + b"\x00"):
        return None
    at = len(_PNG_KEY) + 1
    packed, rest = body[at], body[at + 2 :]
    text = rest.split(b"\x00", 2)[2]
    if not packed:
        return text
    try:
        return zlib.decompressobj().decompress(text, 1 << 20)
    except zlib.error as exc:
        raise ValueError("unreadable XMP") from exc


def _png_with(data: bytes, packet: str) -> bytes:
    ours = _png_chunk(b"iTXt", _PNG_KEY + b"\x00\x00\x00\x00\x00" + packet.encode("utf-8"))
    out, placed = [_PNG], False
    for kind, body in _png_chunks(data):
        if _png_text(kind, body) is not None:
            continue
        if kind == b"IDAT" and not placed:
            out.append(ours)
            placed = True
        out.append(_png_chunk(kind, body))
    return b"".join(out) if placed else data


# ---- jpg ----


def _jpeg_segments(data: bytes) -> tuple[list[tuple[int, bytes]], int]:
    """The segments before the picture's own data, and where that starts."""
    found: list[tuple[int, bytes]] = []
    at = 2
    while True:
        if data[at] != 0xFF:
            raise ValueError("not a jpg segment")
        marker = data[at + 1]
        if marker == 0xDA:
            return found, at
        (size,) = struct.unpack_from(">H", data, at + 2)
        found.append((marker, data[at + 4 : at + 2 + size]))
        at += 2 + size


def _jpeg_with(data: bytes, packet: str) -> bytes:
    ours = _JPEG_KEY + packet.encode("utf-8")
    if len(ours) > _JPEG_ROOM:
        return data
    segments, start = _jpeg_segments(data)
    kept = [s for s in segments if not s[1].startswith(_JPEG_KEY)]
    # After the JFIF and Exif segments, which readers want first.
    first = 0
    while first < len(kept) and (kept[first][0] == 0xE0 or kept[first][1].startswith(b"Exif")):
        first += 1
    kept.insert(first, (0xE1, ours))
    head = b"".join(b"\xff" + bytes([m]) + struct.pack(">H", len(b) + 2) + b for m, b in kept)
    return b"\xff\xd8" + head + data[start:]


# ---- webp ----


def _is_webp(data: bytes) -> bool:
    return data[:4] == b"RIFF" and data[8:12] == b"WEBP"


def _webp_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    found: list[tuple[bytes, bytes]] = []
    at = 12
    while at + 8 <= len(data):
        (size,) = struct.unpack_from("<I", data, at + 4)
        body = data[at + 8 : at + 8 + size]
        if len(body) != size:
            raise ValueError("a webp cut short")
        found.append((data[at : at + 4], body))
        at += 8 + size + size % 2
    return found


def _webp_header(kind: bytes, body: bytes) -> bytes:
    """The extended header a plain webp lacks: its size, and whether it has alpha."""
    if kind == b"VP8L":
        (bits,) = struct.unpack_from("<I", body, 1)
        width, height, alpha = bits & 0x3FFF, bits >> 14 & 0x3FFF, bits >> 28 & 1
    elif kind == b"VP8 ":
        wide, high = struct.unpack_from("<HH", body, 6)
        width, height, alpha = (wide & 0x3FFF) - 1, (high & 0x3FFF) - 1, 0
    else:
        raise ValueError("not a webp picture")
    size = width.to_bytes(3, "little") + height.to_bytes(3, "little")
    return bytes([_WEBP_ALPHA if alpha else 0, 0, 0, 0]) + size


def _webp_with(data: bytes, packet: str) -> bytes:
    chunks = [c for c in _webp_chunks(data) if c[0] != b"XMP "]
    if chunks[0][0] != b"VP8X":
        chunks.insert(0, (b"VP8X", _webp_header(*chunks[0])))
    header = chunks[0][1]
    chunks[0] = (b"VP8X", bytes([header[0] | _WEBP_XMP]) + header[1:])
    chunks.append((b"XMP ", packet.encode("utf-8")))
    body = b"WEBP" + b"".join(
        kind + struct.pack("<I", len(held)) + held + b"\x00" * (len(held) % 2)
        for kind, held in chunks
    )
    return b"RIFF" + struct.pack("<I", len(body)) + body
