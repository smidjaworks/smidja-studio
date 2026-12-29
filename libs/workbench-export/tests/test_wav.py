"""Loop points in a wav, over sounds made by hand."""

import struct
import wave
from io import BytesIO

import pytest

from workbench_export import with_loop

RATE, SAMPLES = 48_000, 5


def _wav(*extra: bytes, channels: int = 1) -> bytes:
    held = BytesIO()
    with wave.open(held, "wb") as made:
        made.setnchannels(channels)
        made.setsampwidth(2)
        made.setframerate(RATE)
        made.writeframes(b"\x01\x02" * SAMPLES * channels)
    body = held.getvalue()[8:] + b"".join(extra)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def _chunk(kind: bytes, body: bytes) -> bytes:
    return kind + struct.pack("<I", len(body)) + body + b"\x00" * (len(body) % 2)


def _loop_of(data: bytes) -> tuple[int, ...]:
    """The sample period, how many loops, and the loop's kind, start, end and count."""
    at = data.index(b"smpl") + 8
    head, loop = struct.unpack_from("<9I", data, at), struct.unpack_from("<6I", data, at + 36)
    return (head[2], head[7], loop[1], loop[2], loop[3], loop[5])


@pytest.mark.parametrize("channels", [1, 2])
def test_a_wav_loops_from_its_first_sample_to_its_last(channels):
    looped = with_loop(_wav(channels=channels))
    assert _loop_of(looped) == (20_833, 1, 0, 0, SAMPLES - 1, 0)
    assert struct.unpack_from("<I", looped, 4) == (len(looped) - 8,)
    with wave.open(BytesIO(looped)) as heard:
        assert heard.getnframes() == SAMPLES
        assert heard.readframes(SAMPLES) == b"\x01\x02" * SAMPLES * channels


def test_a_loop_written_again_changes_nothing_and_other_chunks_stay():
    noted = _wav(_chunk(b"LIST", b"INFOodd"))
    once = with_loop(noted)
    assert with_loop(once) == once
    assert once.startswith(noted[:4]) and noted[8:] in once


@pytest.mark.parametrize(
    "data", [b"", b"fLaC\x00\x00", _wav()[:-3], _wav().replace(b"fmt ", b"nope")]
)
def test_what_is_no_whole_wav_is_answered_as_it_was(data):
    assert with_loop(data) == data
