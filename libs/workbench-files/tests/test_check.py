"""The one check: a file is the kind its bytes say, each reason it is refused for, the base64
path, a registry narrowed and extended, and a probe that says no."""

from __future__ import annotations

import base64

import pytest
from conftest import sample

from workbench_files import (
    CLIPS,
    PICTURES,
    SOUNDS,
    BadRegistry,
    Kind,
    Reason,
    Refused,
    Registry,
    base64_length,
    limited,
)

KB = 1024
MEDIA = Registry([*limited(PICTURES, 2 * KB), *limited(SOUNDS, 16 * KB)])


def refusal(registry: Registry, name: str, data: bytes) -> Refused:
    with pytest.raises(Refused) as caught:
        registry.check(name, data)
    return caught.value


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


# ---- what passes ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "kind", "media"),
    [
        ("dot.png", "png", "image"),
        ("dot.jpg", "jpeg", "image"),
        ("dot.webp", "webp", "image"),
        ("dot.gif", "gif", "image"),
        ("tone.wav", "wav", "audio"),
        ("tone.ogg", "ogg", "audio"),
        ("tone.mp3", "mp3", "audio"),
        ("tone.flac", "flac", "audio"),
    ],
)
def test_a_real_file_is_its_kind_with_its_bytes_and_what_they_were_detected_as(name, kind, media):
    checked = MEDIA.check(name, sample(name))

    assert (checked.kind.id, checked.kind.media) == (kind, media)
    assert checked.name == name and checked.data == sample(name)
    assert checked.detected in checked.kind.content
    assert not checked.renamed and checked.filename == name


def test_a_suffix_in_capitals_or_the_long_one_names_the_same_kind():
    assert MEDIA.check("DOT.JPEG", sample("dot.jpg")).filename == "DOT.JPEG"
    assert MEDIA.named("a.PNG") is MEDIA.get("png")


def test_a_renamed_file_is_taken_as_what_its_bytes_are():
    checked = MEDIA.check("fox.png", sample("dot.jpg"))

    assert checked.kind.id == "jpeg" and checked.detected == "image/jpeg"
    assert checked.name == "fox.png" and checked.renamed and checked.filename == "fox.jpg"
    # A name that says nothing, and one that says another media.
    assert MEDIA.check("fox", sample("dot.png")).filename == "fox.png"
    assert MEDIA.check("fox.final.txt", sample("tone.wav")).filename == "fox.final.wav"
    assert MEDIA.check("fox.png", sample("tone.mp3")).kind.media == "audio"


def test_an_mp3_without_a_tag_is_taken_by_its_name():
    checked = MEDIA.check("step.mp3", sample("bare.mp3"))

    assert checked.kind.id == "mp3" and not checked.renamed
    assert checked.detected in ("", "audio/mpeg")  # puremagic 1.x knows nothing of it


def test_a_kind_that_goes_by_its_name_is_still_what_its_bytes_say_when_they_do():
    assert MEDIA.check("step.mp3", sample("tone.wav")).kind.id == "wav"


# ---- each reason ------------------------------------------------------------------------------


def test_what_is_no_kind_held_is_not_accepted():
    refused = refusal(MEDIA, "notes.txt", b"notes")

    assert (refused.reason, refused.name, refused.kind) == (Reason.NOT_ACCEPTED, "notes.txt", None)
    assert refusal(MEDIA, "dot.bmp", sample("dot.bmp")).reason is Reason.NOT_ACCEPTED
    assert refusal(MEDIA, "clip.mp4", sample("clip.mp4")).reason is Reason.NOT_ACCEPTED


def test_a_name_that_says_a_kind_over_bytes_that_are_none_is_a_mismatch():
    refused = refusal(MEDIA, "not-really.png", b"hello")

    assert refused.reason is Reason.MISMATCH and refused.kind is MEDIA.get("png")
    assert refusal(MEDIA, "not-really.wav", b"hello").kind is MEDIA.get("wav")
    assert refusal(MEDIA, "dot.png", sample("dot.bmp")).reason is Reason.MISMATCH


def test_a_file_past_its_kinds_limit_is_too_large_and_says_the_limit():
    refused = refusal(MEDIA, "tone.flac", sample("tone.flac") + bytes(16 * KB))

    assert (refused.reason, refused.limit) == (Reason.TOO_LARGE, 16 * KB)
    assert refused.kind is MEDIA.get("flac")
    # By the limit of what it is, not of what it is called.
    big_picture = sample("dot.png") + bytes(3 * KB)
    refused = refusal(MEDIA, "dot.wav", big_picture)
    assert (refused.reason, refused.kind, refused.limit) == (
        Reason.TOO_LARGE,
        MEDIA.get("png"),
        2 * KB,
    )
    # Too large for anything is said before the bytes are looked at.
    assert refusal(MEDIA, "huge.png", bytes(2 * KB + 1)).reason is Reason.TOO_LARGE
    nameless = refusal(MEDIA, "huge", bytes(16 * KB + 1))
    assert (nameless.reason, nameless.kind, nameless.limit) == (Reason.TOO_LARGE, None, 16 * KB)


def test_a_kind_with_no_limit_takes_any_size():
    assert Registry(PICTURES).check("dot.png", sample("dot.png") + bytes(64 * KB)).kind.id == "png"


def test_nothing_at_all_is_unreadable():
    assert refusal(MEDIA, "empty.png", b"").reason is Reason.UNREADABLE
    assert refusal(MEDIA, "empty", b"").reason is Reason.UNREADABLE


def test_a_probe_that_says_no_refuses_and_one_that_says_yes_sees_the_bytes():
    seen: list[bytes] = []

    def opens(data: bytes) -> bool:
        seen.append(data)
        return len(data) < 100

    pictures = Registry(limited(PICTURES, None, probe=opens))

    assert pictures.check("dot.png", sample("dot.png")).kind.id == "png"
    refused = refusal(pictures, "dot.jpg", sample("dot.jpg"))
    assert (refused.reason, refused.kind) == (Reason.PROBE_FAILED, pictures.get("jpeg"))
    assert seen == [sample("dot.png"), sample("dot.jpg")]
    # A probe is asked only of bytes that passed as its kind.
    assert refusal(pictures, "not-really.png", b"hello").reason is Reason.MISMATCH
    assert len(seen) == 2


def test_a_kind_that_goes_by_its_name_is_decided_by_its_probe():
    sounds = Registry(limited(SOUNDS, None, probe=lambda data: data != b"hello"))

    assert sounds.check("step.mp3", sample("bare.mp3")).kind.id == "mp3"
    assert refusal(sounds, "step.mp3", b"hello").reason is Reason.PROBE_FAILED
    # Only its own name vouches for it.
    assert refusal(sounds, "step.wav", b"hello").reason is Reason.MISMATCH


# ---- base64 -----------------------------------------------------------------------------------


def test_base64_text_is_decoded_and_checked_the_same():
    checked = MEDIA.check_base64("fox.png", b64(sample("dot.jpg")))

    assert checked.kind.id == "jpeg" and checked.data == sample("dot.jpg")
    with pytest.raises(Refused) as caught:
        MEDIA.check_base64("notes.txt", b64(b"notes"))
    assert caught.value.reason is Reason.NOT_ACCEPTED


def test_text_that_is_not_base64_is_unreadable():
    with pytest.raises(Refused) as caught:
        MEDIA.check_base64("a.png", "not base64!")

    assert (caught.value.reason, caught.value.name) == (Reason.UNREADABLE, "a.png")


def test_text_longer_than_the_limit_allows_is_refused_before_it_is_decoded():
    limit = 2 * KB
    assert base64_length(limit) == len(b64(bytes(limit)))
    # Not base64 at all: decoding it would say unreadable, so it was never decoded.
    with pytest.raises(Refused) as caught:
        MEDIA.check_base64("huge.png", "!" * (base64_length(limit) + 1))
    assert (caught.value.reason, caught.value.limit) == (Reason.TOO_LARGE, limit)
    with pytest.raises(Refused) as caught:
        MEDIA.check_base64("huge", "!" * (base64_length(16 * KB) + 1))
    assert (caught.value.reason, caught.value.kind) == (Reason.TOO_LARGE, None)
    with pytest.raises(Refused) as caught:
        MEDIA.check_base64("fits.png", "!" * base64_length(limit))
    assert caught.value.reason is Reason.UNREADABLE


# ---- narrowing --------------------------------------------------------------------------------


def test_a_narrowed_registry_says_a_kind_is_not_allowed_rather_than_unknown():
    pictures = MEDIA.only(media="image")

    assert pictures.check("dot.png", sample("dot.png")).kind.id == "png"
    refused = refusal(pictures, "tone.wav", sample("tone.wav"))
    assert (refused.reason, refused.kind) == (Reason.NOT_ALLOWED, MEDIA.get("wav"))
    # What it is called and what it is are both off: before its bytes are held against it.
    assert refusal(pictures, "not-really.wav", b"hello").reason is Reason.NOT_ALLOWED
    assert refusal(pictures, "huge.wav", bytes(16 * KB + 1)).reason is Reason.NOT_ALLOWED
    # A sound called a picture is still a sound.
    assert refusal(pictures, "tone.png", sample("tone.wav")).reason is Reason.NOT_ALLOWED
    assert refusal(pictures, "notes.txt", b"notes").reason is Reason.NOT_ACCEPTED


def test_narrowing_is_by_id_or_media_and_only_ever_narrows():
    some = MEDIA.only("png", "wav")

    assert some.allowed == {"png", "wav"} and some.suffixes() == (".png", ".wav")
    assert some.only(media=("audio", "video")).allowed == {"wav"}
    assert some.only("gif").allowed == frozenset()
    assert MEDIA.only(media="image").suffixes() == (".png", ".jpg", ".jpeg", ".webp", ".gif")
    assert MEDIA.allowed == {kind.id for kind in MEDIA.kinds}  # the one narrowed is untouched
    with pytest.raises(BadRegistry):
        MEDIA.only("tga")


# ---- extending --------------------------------------------------------------------------------


def test_a_new_kind_is_a_declaration_and_nothing_else():
    bmp = Kind("bmp", "image", (".bmp",), ("image/x-ms-bmp", "image/bmp"), max_bytes=KB)
    wider = MEDIA.extended(bmp)

    checked = wider.check("dot.bmp", sample("dot.bmp"))
    assert checked.kind is bmp and checked.detected == "image/x-ms-bmp"
    assert wider.check("dot.png", sample("dot.bmp")).filename == "dot.bmp"
    assert refusal(MEDIA, "dot.bmp", sample("dot.bmp")).reason is Reason.NOT_ACCEPTED


def test_a_new_media_is_only_a_word():
    clips = MEDIA.extended(*limited(CLIPS, 4 * KB))

    assert clips.check("clip.mp4", sample("clip.mp4")).kind.media == "video"
    assert clips.check("clip.webm", sample("clip.webm")).kind.id == "webm"
    font = Kind("ttf", "font", (".ttf",), by_name=True)
    assert MEDIA.extended(font).check("pixel.ttf", b"whatever a font is").kind.media == "font"


def test_otherwise_takes_what_is_no_kind_held_and_its_probe_decides():
    whatever_opens = Kind("picture", "image", max_bytes=KB, probe=lambda data: data != b"hello")
    pictures = Registry(limited(PICTURES, KB), otherwise=whatever_opens)

    assert pictures.check("dot.png", sample("dot.png")).kind.id == "png"
    checked = pictures.check("dot.bmp", sample("dot.bmp"))
    assert checked.kind is whatever_opens and checked.detected == ""
    assert not checked.renamed and checked.filename == "dot.bmp"
    # A name that says a kind its bytes are not is no mismatch here: the probe is asked.
    assert pictures.check("dot.png", sample("dot.bmp")).kind is whatever_opens
    assert refusal(pictures, "not-really.png", b"hello").reason is Reason.PROBE_FAILED
    assert refusal(pictures, "huge", bytes(KB + 1)).reason is Reason.TOO_LARGE
    # With no kinds and no probe it is a limit and nothing more.
    anything = Registry((), otherwise=Kind("file", "file", max_bytes=KB))
    assert anything.check_base64("notes.txt", b64(b"notes")).data == b"notes"
    assert refusal(anything, "notes.txt", bytes(KB + 1)).limit == KB


def test_a_registry_that_contradicts_itself_is_refused_when_built():
    png = MEDIA.get("png")

    with pytest.raises(BadRegistry):
        Registry([png, png])
    with pytest.raises(BadRegistry):
        Registry([png, Kind("apng", "image", (".png",))])
    with pytest.raises(BadRegistry):
        Registry([Kind("tga", "image", ("TGA",))])
    with pytest.raises(BadRegistry):
        Registry([png], allowed=["gif"])
    with pytest.raises(KeyError):
        MEDIA.get("tga")
