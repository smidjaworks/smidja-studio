"""Import into the assets (docs/spec/sections/assets.md, import): pictures and sounds from the
person's disk are kept at once under their file names, a file already held is not added twice,
a refused file is answered by name without stopping the others, settings › assets says which
kinds come in, a check answers the same with nothing kept, and ``imported:yes`` finds them."""

from __future__ import annotations

import base64
import io

from conftest import PNG_1x1, get_json, post_json
from core.test_audit import until
from PIL import Image

from asset_workbench.features.gallery.importing import KINDS
from asset_workbench.settings_registry import IMPORT_KINDS

WAV = b"RIFF$\x00\x00\x00WAVEfmt " + bytes(28)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _png(colour: tuple[int, int, int]) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (4, 3), colour).save(out, "PNG")
    return out.getvalue()


def _files(*files: tuple[str, bytes]) -> list[dict[str, str]]:
    return [{"name": name, "data": _b64(data)} for name, data in files]


def _import(wb, *files: tuple[str, bytes], path="/assets/import", **more):
    status, answer = post_json(wb.base, path, {"files": _files(*files), **more})
    assert status == 200, answer
    return answer["files"]


def _entries(wb, q="state:kept"):
    return get_json(wb.base, f"/assets.json?q={q.replace(':', '%3A').replace(' ', '%20')}")[
        "entries"
    ]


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
    again = _import(workbench, ("renamed.png", PNG_1x1), ("other.png", _png((9, 9, 9))))

    assert [f["outcome"] for f in again] == ["held", "new"]
    assert again[0]["id"] == first[0]["id"]
    assert len(_entries(workbench)) == 2
    # The same file twice in one request is one entry.
    twice = _import(workbench, ("a.png", _png((1, 2, 3))), ("b.png", _png((1, 2, 3))))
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


def test_a_file_too_large_is_refused_by_its_kinds_limit(workbench):
    files = _import(workbench, ("huge.png", bytes(12 * 1024 * 1024 + 1)))

    assert files[0]["outcome"] == "refused"
    assert files[0]["error"]["code"] == "library.upload_too_large"
    assert files[0]["error"]["params"] == {"name": "huge.png", "mb": 12}
    assert _entries(workbench) == []


def test_a_kind_switched_off_in_settings_is_refused_by_name(workbench):
    status, saved = post_json(workbench.base, "/settings", {"import_kinds": ["pictures"]})
    assert status == 200 and saved["import_kinds"] == ["pictures"]

    files = _import(workbench, ("jump.wav", WAV), ("fox.png", PNG_1x1))

    assert [f["outcome"] for f in files] == ["refused", "new"]
    assert files[0]["error"]["code"] == "assets.import_sounds_off"
    post_json(workbench.base, "/settings", {"import_kinds": ["sounds"]})
    files = _import(workbench, ("deer.png", _png((5, 5, 5))))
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
        ("deer.png", _png((7, 7, 7))),
        ("deer-copy.png", _png((7, 7, 7))),
        ("notes.txt", b"notes"),
        path="/assets/import/check",
    )

    assert [f["outcome"] for f in files] == ["held", "new", "held", "refused"]
    assert all("id" not in f for f in files)
    assert len(_entries(workbench)) == 1
    assert len(list((workbench.project / "references").iterdir())) == 1
    # A check is not a change: the trail has the import alone.
    logged = until(workbench, lambda entries: len(entries) > 0, source="request")
    assert [entry["action"] for entry in logged] == ["POST /assets/import"]


def test_imported_files_are_found_and_counted_as_from_disk(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    _import(workbench, ("fox.png", PNG_1x1), ("jump.wav", WAV))

    found = _entries(workbench, "imported:yes")
    assert sorted(entry["label"] for entry in found) == ["fox", "jump"]
    facets = get_json(workbench.base, "/assets/facets")
    assert facets["imported"] == 2 and facets["states"]["to_review"] == 8
    assert get_json(workbench.base, "/assets/facets?q=state%3Areview")["imported"] == 0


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
