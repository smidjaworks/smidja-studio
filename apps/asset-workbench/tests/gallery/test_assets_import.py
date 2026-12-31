"""Import into the assets (docs/spec/sections/assets.md, import): pictures and sounds from the
person's disk are kept at once under their file names, a file already held is not added twice,
a refused file is answered by name without stopping the others, settings › assets says which
kinds come in, a check answers the same with nothing kept, and ``imported:yes`` finds them. A
file is what its bytes are: a renamed one comes in as itself, and a sound is one the waveform's
reader reads, whatever it is called."""

from __future__ import annotations

import io
import random
from pathlib import Path

from conftest import PNG_1x1, get_json, png, post_json, upload, wav_bytes
from core.test_audit import trail_until
from PIL import Image

from asset_workbench.features.gallery.importing import KINDS
from asset_workbench.settings_registry import IMPORT_KINDS
from asset_workbench.web.wire import MAX_UPLOAD_BYTES

# What a sound's file starts with, and nothing a reader could play.
WAV_HEADER_ONLY = b"RIFF$\x00\x00\x00WAVEfmt " + bytes(28)


# A tenth of a second of quiet: a sound the track tile can draw.
WAV = wav_bytes()


def _mp3_without_a_tag() -> bytes:
    """A real mp3 that starts with a bare frame (no ID3 tag, no Xing frame) at 16 kHz, which
    puremagic 1.x has no magic number for."""
    import av

    out = io.BytesIO()
    with av.open(out, "w", format="mp3", options={"id3v2_version": "0", "write_xing": "0"}) as mp3:
        stream = mp3.add_stream("libmp3lame", rate=16000)
        stream.layout = "mono"
        frame = av.AudioFrame(format=stream.format.name, layout="mono", samples=576)
        for plane in frame.planes:
            plane.update(bytes(plane.buffer_size))
        frame.sample_rate = 16000
        for packet in [*stream.encode(frame), *stream.encode(frame), *stream.encode(None)]:
            mp3.mux(packet)
    return out.getvalue()


def _jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (4, 3), (200, 30, 30)).save(out, "JPEG")
    return out.getvalue()


def _files(*files: tuple[str, bytes]) -> list[dict[str, str]]:
    return [upload(name, data) for name, data in files]


def _import(wb, *files: tuple[str, bytes], path="/assets/import", **more):
    status, answer = post_json(wb.base, path, {"files": _files(*files), **more})
    assert status == 200, answer
    return answer["files"]


def _entries(wb, q="state:kept"):
    return get_json(
        wb.base, f"/assets.json?rows=full&q={q.replace(':', '%3A').replace(' ', '%20')}"
    )["entries"]


def test_the_settings_chips_are_the_kinds_import_knows():
    assert [kind.id for kind in KINDS] == [value for value, _ in IMPORT_KINDS]


def test_pictures_and_sounds_are_kept_at_once_under_their_names(workbench):
    files = _import(workbench, ("fox-idle.png", PNG_1x1), ("jump.wav", WAV), tags=["Hand Drawn"])

    assert [(f["name"], f["outcome"], f["kind"]) for f in files] == [
        ("fox-idle.png", "new", "still"),
        ("jump.wav", "new", "track"),
    ]
    kept = {entry["id"]: entry for entry in _entries(workbench)}
    picture, sound = kept[files[0]["id"]], kept[files[1]["id"]]
    assert picture["label"] == "fox-idle" and picture["kind"] == "still"
    assert picture["prompt"] == "" and picture["seed"] is None and picture["imported"] is True
    assert picture["tags"] == ["hand drawn"] and picture["exists"]
    assert (picture["width"], picture["height"]) == (1, 1)
    assert sound["label"] == "jump" and sound["kind"] == "track" and sound["imported"] is True
    # Copied into the game, and from there into the library folder.
    assert len(list((workbench.project / "references").iterdir())) == 2
    assert str(workbench.library) in picture["file"]


def test_a_file_already_held_is_not_added_twice(workbench):
    first = _import(workbench, ("fox.png", PNG_1x1))
    again = _import(workbench, ("renamed.png", PNG_1x1), ("other.png", png(4, 3, (9, 9, 9))))

    assert [f["outcome"] for f in again] == ["held", "new"]
    assert again[0]["id"] == first[0]["id"]
    assert len(_entries(workbench)) == 2
    # The same file twice in one request is one entry.
    twice = _import(workbench, ("a.png", png(4, 3, (1, 2, 3))), ("b.png", png(4, 3, (1, 2, 3))))
    assert [f["outcome"] for f in twice] == ["new", "held"] and twice[0]["id"] == twice[1]["id"]


def test_a_refused_file_is_named_with_its_code_and_the_others_come_in(workbench):
    files = _import(
        workbench,
        ("notes.txt", b"notes"),
        ("fox.png", PNG_1x1),
        ("not-really.png", b"hello"),
    )

    assert [f["outcome"] for f in files] == ["refused", "new", "refused"]
    assert files[0]["error"]["code"] == "assets.import_not_media"
    assert files[0]["error"]["message"] == "notes.txt is not a picture or a sound"
    assert files[0]["error"]["params"] == {"name": "notes.txt"}
    assert files[2]["error"]["code"] == "assets.import_not_picture"
    assert len(_entries(workbench)) == 1
    status, unreadable = post_json(
        workbench.base, "/assets/import", {"files": [{"name": "a.png", "data": "not base64!"}]}
    )
    assert status == 200 and unreadable["files"][0]["error"]["code"] == "library.upload_unreadable"


def test_a_sound_is_one_the_waveforms_reader_reads_not_one_by_its_name(workbench):
    files = _import(
        workbench,
        ("notes-renamed.wav", b"just some notes"),
        ("header-only.wav", WAV_HEADER_ONLY),
        ("jump.wav", WAV),
    )

    assert [f["outcome"] for f in files] == ["refused", "refused", "new"]
    assert files[0]["error"]["code"] == "assets.import_not_sound"
    assert files[0]["error"]["message"] == "notes-renamed.wav is not a sound"
    assert files[0]["error"]["params"] == {"name": "notes-renamed.wav"}
    assert files[1]["error"]["code"] == "assets.import_not_sound"
    # The one that came in is one the tile can draw.
    peaks = get_json(workbench.base, f"/library/peaks/{files[2]['id']}?bars=8")
    assert len(peaks["peaks"]) == 8 and peaks["seconds"] == 0.1


def test_an_mp3_without_a_tag_comes_in_by_its_name_and_the_reader(workbench):
    mp3 = _mp3_without_a_tag()
    assert mp3[:2] == b"\xff\xf3"  # a bare MPEG-2 frame: no ID3 tag before it

    files = _import(workbench, ("step.mp3", mp3), ("not-really.mp3", b"just some notes"))

    assert [f["outcome"] for f in files] == ["new", "refused"]
    assert files[0]["kind"] == "track"
    assert files[1]["error"]["code"] == "assets.import_not_sound"
    assert get_json(workbench.base, f"/library/peaks/{files[0]['id']}?bars=8")["seconds"] > 0


def test_a_renamed_file_comes_in_as_what_its_bytes_are(workbench):
    files = _import(
        workbench, ("fox.png", _jpeg()), ("jump.txt", WAV), ("deer", png(4, 3, (3, 3, 3)))
    )

    assert [(f["name"], f["outcome"], f["kind"]) for f in files] == [
        ("fox.png", "new", "still"),
        ("jump.txt", "new", "track"),
        ("deer", "new", "still"),
    ]
    kept = {entry["id"]: entry for entry in _entries(workbench)}
    fox, jump, deer = (kept[f["id"]] for f in files)
    # Labelled as it was called, stored as what it is.
    assert (fox["label"], Path(fox["file"]).suffix) == ("fox", ".jpg")
    assert (jump["label"], Path(jump["file"]).suffix) == ("jump", ".wav")
    assert (deer["label"], Path(deer["file"]).suffix) == ("deer", ".png")


def test_a_kind_switched_off_is_refused_whatever_the_file_is_called(workbench):
    post_json(workbench.base, "/settings", {"import_kinds": ["pictures"]})

    files = _import(workbench, ("jump.png", WAV), ("not-really.wav", b"notes"))

    assert [f["error"]["code"] for f in files] == ["assets.import_sounds_off"] * 2


def test_an_empty_file_could_not_be_read(workbench):
    files = _import(workbench, ("empty.png", b""))

    assert files[0]["error"]["code"] == "library.upload_unreadable"


def test_a_file_too_large_is_refused_by_its_kinds_limit(workbench):
    files = _import(workbench, ("huge.png", bytes(MAX_UPLOAD_BYTES + 1)))

    assert files[0]["outcome"] == "refused"
    assert files[0]["error"]["code"] == "library.upload_too_large"
    assert files[0]["error"]["params"] == {"name": "huge.png", "mb": 64}
    assert _entries(workbench) == []


def test_a_picture_of_many_megabytes_comes_in(workbench):
    # Noise hardly packs, so the file is about as large as its pixels: 27 MB.
    out = io.BytesIO()
    Image.frombytes("RGB", (3000, 3000), random.Random(1).randbytes(27_000_000)).save(
        out, "PNG", compress_level=0
    )

    files = _import(workbench, ("upscaled.png", out.getvalue()))

    assert [f["outcome"] for f in files] == ["new"]
    assert [entry["label"] for entry in _entries(workbench)] == ["upscaled"]


def test_a_kind_switched_off_in_settings_is_refused_by_name(workbench):
    status, saved = post_json(workbench.base, "/settings", {"import_kinds": ["pictures"]})
    assert status == 200 and saved["import_kinds"] == ["pictures"]

    files = _import(workbench, ("jump.wav", WAV), ("fox.png", PNG_1x1))

    assert [f["outcome"] for f in files] == ["refused", "new"]
    assert files[0]["error"]["code"] == "assets.import_sounds_off"
    post_json(workbench.base, "/settings", {"import_kinds": ["sounds"]})
    files = _import(workbench, ("deer.png", png(4, 3, (5, 5, 5))))
    assert files[0]["error"]["code"] == "assets.import_pictures_off"


def test_import_keeps_at_least_one_kind_and_only_kinds_it_knows(workbench):
    status, refused = post_json(workbench.base, "/settings", {"import_kinds": []})
    assert status == 400 and refused["code"] == "settings.none_on"
    status, refused = post_json(workbench.base, "/settings", {"import_kinds": ["clips"]})
    assert status == 400 and refused["code"] == "settings.not_among"
    status, saved = post_json(workbench.base, "/settings", {"import_kinds": ["sounds", "pictures"]})
    assert status == 200 and saved["import_kinds"] == ["pictures", "sounds"]
    assert saved["import_list_first"] is False


def test_an_empty_or_overfull_body_is_refused_whole(workbench):
    assert post_json(workbench.base, "/assets/import", {"files": []})[0] == 400
    many = _files(*[(f"{n}.png", PNG_1x1) for n in range(21)])
    assert post_json(workbench.base, "/assets/import", {"files": many})[0] == 400
    assert post_json(workbench.base, "/assets/import/check", {"files": []})[0] == 400


def test_a_check_answers_the_same_and_keeps_nothing(workbench):
    _import(workbench, ("fox.png", PNG_1x1))

    files = _import(
        workbench,
        ("fox-again.png", PNG_1x1),
        ("deer.png", png(4, 3, (7, 7, 7))),
        ("deer-copy.png", png(4, 3, (7, 7, 7))),
        ("notes.txt", b"notes"),
        path="/assets/import/check",
    )

    assert [f["outcome"] for f in files] == ["held", "new", "held", "refused"]
    assert all("id" not in f for f in files)
    assert len(_entries(workbench)) == 1
    assert len(list((workbench.project / "references").iterdir())) == 1
    # A check is not a change: the trail has the import alone.
    logged = trail_until(workbench, lambda entries: len(entries) > 0, source="request")
    assert [entry["action"] for entry in logged] == ["POST /assets/import"]


def _counted(workbench, group, q=""):
    answer = get_json(workbench.base, f"/assets/facets?of={group}&q={q}")
    return {one["value"]: one["count"] for one in answer["groups"][group]["items"]}


def test_imported_files_are_found_and_counted_as_from_disk(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    _import(workbench, ("fox.png", PNG_1x1), ("jump.wav", WAV))

    found = _entries(workbench, "imported:yes")
    assert sorted(entry["label"] for entry in found) == ["fox", "jump"]
    assert _counted(workbench, "marks")["imported"] == 2
    assert _counted(workbench, "states")["to_review"] == 8
    assert _counted(workbench, "marks", "state%3Areview")["imported"] == 0


def test_an_import_is_in_the_activity_once_with_its_counts(workbench):
    _import(workbench, ("fox.png", PNG_1x1), ("jump.wav", WAV), ("notes.txt", b"notes"))
    _import(workbench, ("fox.png", PNG_1x1))  # held already: nothing came in

    events = [
        e for e in get_json(workbench.base, "/events.json")["events"] if e["kind"] == "imported"
    ]
    assert len(events) == 1
    assert (events[0]["count"], events[0]["pictures"], events[0]["sounds"]) == (2, 1, 1)


def test_a_file_imported_then_removed_can_be_imported_again(workbench):
    first = _import(workbench, ("fox.png", PNG_1x1))
    post_json(workbench.base, "/assets/remove", {"ids": [first[0]["id"]]})
    assert _entries(workbench) == []

    again = _import(workbench, ("fox.png", PNG_1x1))

    assert again[0]["outcome"] == "new" and len(_entries(workbench)) == 1
