"""A wav that says it plays round and round: its loop points, in the file itself.

``with_loop`` puts a ``smpl`` chunk with one loop over the whole sound at the end of a wav, where
Godot's importer, samplers and sound editors look for it. No sample is touched and every other
chunk stays as it is, so writing it twice is the same as once.

A file that is no wav, holds no sound or is cut short is answered as it was: a loop is never worth
an export.
"""

from __future__ import annotations

import struct

# Nobody's sampler, played at its own pitch (the middle C, 60), looping forwards for ever.
_MIDDLE_C, _FORWARD, _FOR_EVER = 60, 0, 0


def with_loop(data: bytes) -> bytes:
    """The wav with one loop, from its first sample to its last, in place of any it had."""
    try:
        chunks = _chunks(data)
        held = dict(chunks)
        (rate,) = struct.unpack_from("<I", held[b"fmt "], 4)
        (frame_size,) = struct.unpack_from("<H", held[b"fmt "], 12)
        loop = _loop(rate, len(held[b"data"]) // frame_size)
    except (struct.error, KeyError, ValueError, ZeroDivisionError):
        return data
    kept = [(kind, body) for kind, body in chunks if kind != b"smpl"]
    return _riff([*kept, (b"smpl", loop)])


def _loop(rate: int, samples: int) -> bytes:
    if not samples:
        raise ValueError("a wav with no sound in it")
    head = (0, 0, round(1_000_000_000 / rate), _MIDDLE_C, 0, 0, 0, 1, 0)
    return struct.pack("<9I", *head) + struct.pack("<6I", 0, _FORWARD, 0, samples - 1, 0, _FOR_EVER)


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a wav")
    found: list[tuple[bytes, bytes]] = []
    at = 12
    while at + 8 <= len(data):
        (size,) = struct.unpack_from("<I", data, at + 4)
        body = data[at + 8 : at + 8 + size]
        if len(body) != size:
            raise ValueError("a wav cut short")
        found.append((data[at : at + 4], body))
        at += 8 + size + size % 2
    return found


def _riff(chunks: list[tuple[bytes, bytes]]) -> bytes:
    body = b"WAVE" + b"".join(
        kind + struct.pack("<I", len(held)) + held + b"\x00" * (len(held) % 2)
        for kind, held in chunks
    )
    return b"RIFF" + struct.pack("<I", len(body)) + body
