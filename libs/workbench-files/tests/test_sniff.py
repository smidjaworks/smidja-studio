"""What puremagic says of real files, on whichever of its versions the interpreter gets
(1.x under Python 3.11, 2.x from 3.12): each ready-made kind's ``content`` answers its own
sample, and what it cannot know is declared so (``by_name``)."""

from __future__ import annotations

import pytest
from conftest import sample

from workbench_files import CLIPS, MP3, PICTURES, SOUNDS, Kind, sniff

SAMPLE_OF = {
    "png": "dot.png",
    "jpeg": "dot.jpg",
    "webp": "dot.webp",
    "gif": "dot.gif",
    "wav": "tone.wav",
    "ogg": "tone.ogg",
    "mp3": "tone.mp3",
    "flac": "tone.flac",
    "mp4": "clip.mp4",
    "webm": "clip.webm",
}


@pytest.mark.parametrize("kind", [*PICTURES, *SOUNDS, *CLIPS], ids=lambda kind: kind.id)
def test_each_ready_made_kind_knows_its_own_file_and_no_other(kind: Kind):
    said = {other: sniff(sample(file)) for other, file in SAMPLE_OF.items()}

    assert set(said[kind.id]) & set(kind.content)
    others = [other for other, words in said.items() if set(words) & set(kind.content)]
    assert others == [kind.id]


def test_the_likeliest_thing_said_of_a_file_is_its_own_kind():
    assert sniff(sample("dot.png"))[0] == "image/png"
    assert sniff(sample("tone.flac"))[0] == "audio/flac"


def test_only_the_surest_matches_count():
    """Every RIFF file shares four bytes, and puremagic lists a dozen kinds for them."""
    assert "audio/wav" not in sniff(sample("dot.webp"))
    assert "image/webp" not in sniff(sample("tone.wav"))


def test_text_nothing_and_an_unknown_format_say_nothing_of_a_kind():
    assert sniff(b"") == []
    assert sniff(b"hello") == []
    known = {word for kind in (*PICTURES, *SOUNDS, *CLIPS) for word in kind.content}
    assert not set(sniff(bytes(64))) & known
    assert not set(sniff(sample("dot.bmp"))) & known


def test_an_mp3_without_a_tag_is_why_mp3_goes_by_its_name():
    """puremagic 1.x says nothing of a bare frame, 2.x says mp3 with little confidence: the
    kind is declared ``by_name`` so both take the file, and no other ready-made kind is."""
    said = sniff(sample("bare.mp3"))

    assert said == [] or "audio/mpeg" in said
    assert MP3.by_name
    assert [kind.id for kind in (*PICTURES, *SOUNDS, *CLIPS) if kind.by_name] == ["mp3"]
