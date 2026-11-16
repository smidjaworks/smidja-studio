"""Saved palettes, kept for every game (canvas 2026-11-16, LA): the store in the home's
palettes.json and its routes, an extract-palette file imported, and every refusal."""

from __future__ import annotations

import base64
import json

import pytest
from conftest import PNG_1x1, get_json, post_json

from asset_workbench.services.saved_palettes import MAX_PALETTES, SavedPalettes
from sprite_workbench.web.errors import Exists, Invalid, Missing

EXTRACTED = {
    "$schema": "https://smidja.studio/schema/palette-extractor/1/palette.schema.json",
    "version": 1,
    "name": "fox-girl",
    "count": 3,
    "colors": [
        {"index": 0, "hex": "#E8C4AA", "rgb": [232, 196, 170], "role": "dominant"},
        {"index": 1, "hex": "#be281e", "rgb": [190, 40, 30], "role": "accent"},
        {"index": 2, "hex": "#281e32", "rgb": [40, 30, 50], "role": "detail"},
    ],
}


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def test_a_palette_is_kept_named_with_its_colours_and_their_names(tmp_path):
    store = SavedPalettes(tmp_path / "palettes.json")
    assert store.palettes() == []
    saved = store.save(
        "  fox   girl ",
        [{"hex": "E8C4AA", "name": " skin "}, {"hex": "#BE281E"}, {"hex": "#281e32", "name": ""}],
        made_from="board swatches",
    )
    assert saved["name"] == "fox girl"
    assert saved["colours"] == [
        {"hex": "#e8c4aa", "name": "skin"},
        {"hex": "#be281e"},
        {"hex": "#281e32"},
    ]
    assert saved["made_from"] == "board swatches"
    # Read fresh from the file, by name.
    store.save("autumn", [{"hex": "#aa5500"}])
    assert [p["name"] for p in SavedPalettes(tmp_path / "palettes.json").palettes()] == [
        "autumn",
        "fox girl",
    ]


def test_saving_over_one_by_id_replaces_its_colours_and_keeps_where_they_came_from(tmp_path):
    store = SavedPalettes(tmp_path / "palettes.json")
    first = store.save("fox", [{"hex": "#111111"}], made_from="generate")
    again = store.save("fox", [{"hex": "#222222"}, {"hex": "#333333"}], palette_id=first["id"])
    assert again["id"] == first["id"]
    assert again["made_from"] == "generate"
    assert [c["hex"] for c in store.palettes()[0]["colours"]] == ["#222222", "#333333"]
    assert len(store.palettes()) == 1


def test_a_name_another_palette_has_is_refused_whatever_its_case(tmp_path):
    store = SavedPalettes(tmp_path / "palettes.json")
    store.save("Fox", [{"hex": "#111111"}])
    other = store.save("wolf", [{"hex": "#222222"}])
    with pytest.raises(Exists) as caught:
        store.save("fox", [{"hex": "#333333"}])
    assert caught.value.code == "palettes.name_taken"
    with pytest.raises(Exists):
        store.rename(other["id"], "FOX")
    # A palette may keep its own name, in another case.
    assert store.rename(other["id"], "Wolf")["name"] == "Wolf"


@pytest.mark.parametrize(
    ("name", "colours", "code"),
    [
        ("   ", [{"hex": "#111111"}], "palettes.no_name"),
        ("x" * 61, [{"hex": "#111111"}], "palettes.name_too_long"),
        ("fox", [], "palettes.no_colours"),
        ("fox", [{"hex": "#12345"}], "palettes.not_a_colour"),
        ("fox", [{"hex": "red"}], "palettes.not_a_colour"),
        ("fox", [{"hex": "#111111", "name": "n" * 41}], "palettes.colour_name_too_long"),
        ("fox", [{"hex": "#111111"}] * 257, "palettes.too_many_colours"),
    ],
)
def test_a_bad_palette_is_refused_and_nothing_is_written(tmp_path, name, colours, code):
    store = SavedPalettes(tmp_path / "palettes.json")
    with pytest.raises(Invalid) as caught:
        store.save(name, colours)
    assert caught.value.code == code
    assert not (tmp_path / "palettes.json").exists()


def test_rename_and_remove_name_a_palette_that_is_there(tmp_path):
    store = SavedPalettes(tmp_path / "palettes.json")
    kept = store.save("fox", [{"hex": "#111111"}])
    for call in (lambda: store.rename("nope", "x"), lambda: store.remove("nope")):
        with pytest.raises(Missing) as caught:
            call()
        assert caught.value.code == "palettes.missing"
    store.remove(kept["id"])
    assert store.palettes() == []


def test_at_most_so_many_palettes_are_kept(tmp_path):
    path = tmp_path / "palettes.json"
    rows = [
        {"id": f"p{n}", "name": f"p{n}", "colours": [{"hex": "#000000"}]}
        for n in range(MAX_PALETTES)
    ]
    path.write_text(json.dumps({"palettes": rows}), encoding="utf-8")
    with pytest.raises(Invalid) as caught:
        SavedPalettes(path).save("one more", [{"hex": "#111111"}])
    assert caught.value.code == "palettes.too_many"


def test_a_hand_edited_file_keeps_only_its_palettes(tmp_path):
    path = tmp_path / "palettes.json"
    path.write_text(
        json.dumps(
            {
                "palettes": [
                    {"id": "a", "name": "kept", "colours": [{"hex": "#000000"}]},
                    {"id": "b", "colours": []},
                    "junk",
                ]
            }
        ),
        encoding="utf-8",
    )
    assert [p["name"] for p in SavedPalettes(path).palettes()] == ["kept"]


def test_the_routes_list_save_rename_and_remove_in_the_home(workbench):
    base = workbench.base
    assert get_json(base, "/palettes.json") == {"palettes": []}
    status, made = post_json(
        base,
        "/palettes/save",
        {"name": "fox", "colours": [{"hex": "#E8C4AA", "name": "skin"}], "made_from": "generate"},
    )
    assert status == 200, made
    assert made["colours"] == [{"hex": "#e8c4aa", "name": "skin"}]
    on_disk = json.loads((workbench.home / "palettes.json").read_text(encoding="utf-8"))
    assert on_disk["palettes"][0]["name"] == "fox"

    status, renamed = post_json(base, "/palettes/rename", {"id": made["id"], "name": "vixen"})
    assert status == 200 and renamed["name"] == "vixen"
    status, refused = post_json(
        base, "/palettes/save", {"name": "VIXEN", "colours": [{"hex": "#000000"}]}
    )
    assert status == 409 and refused["code"] == "palettes.name_taken"
    assert refused["params"] == {"name": "VIXEN"}

    status, gone = post_json(base, "/palettes/remove", {"id": made["id"]})
    assert status == 200 and gone == {"removed": made["id"]}
    status, missing = post_json(base, "/palettes/remove", {"id": made["id"]})
    assert status == 404 and missing["code"] == "palettes.missing"
    status, bad = post_json(base, "/palettes/save", {"name": "x", "colours": [{"hex": "nope"}]})
    assert status == 400 and bad["code"] == "palettes.not_a_colour"


def test_an_extract_palette_file_is_imported_in_its_order_and_a_taken_name_gets_a_number(
    workbench,
):
    base = workbench.base
    body = {"name": "fox-girl.json", "data": _b64(json.dumps(EXTRACTED).encode())}
    status, first = post_json(base, "/palettes/import", body)
    assert status == 200, first
    assert first["name"] == "fox-girl"
    assert [c["hex"] for c in first["colours"]] == ["#e8c4aa", "#be281e", "#281e32"]
    assert first["made_from"] == "extract-palette: fox-girl.json"
    status, second = post_json(base, "/palettes/import", body)
    assert status == 200 and second["name"] == "fox-girl (2)"
    # A file with no name of its own is named after the file.
    unnamed = {k: v for k, v in EXTRACTED.items() if k != "name"}
    status, third = post_json(
        base, "/palettes/import", {"name": "hero.json", "data": _b64(json.dumps(unnamed).encode())}
    )
    assert status == 200 and third["name"] == "hero"


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        # a picture, whatever it is called, is no JSON file
        ("fox.json", PNG_1x1, "palettes.import_not_json"),
        ("fox.png", PNG_1x1, "palettes.import_not_json"),
        # text that is not JSON
        ("fox.json", b"colors: none", "palettes.import_not_json"),
        # JSON that is no palette
        ("fox.json", json.dumps({"colors": []}).encode(), "palettes.import_not_a_palette"),
        (
            "fox.json",
            json.dumps({"colors": [{"rgb": [1, 2, 3]}]}).encode(),
            "palettes.import_not_a_palette",
        ),
        ("fox.json", b"", "palettes.import_unreadable"),
    ],
)
def test_a_file_that_is_no_palette_is_refused_in_its_own_words(workbench, name, data, code):
    status, refused = post_json(
        workbench.base, "/palettes/import", {"name": name, "data": _b64(data)}
    )
    assert status == 400, refused
    assert refused["code"] == code
    assert get_json(workbench.base, "/palettes.json") == {"palettes": []}


def test_a_file_too_large_is_refused_before_it_is_read(workbench):
    big = b'{"colors": [' + b" " * (2 * 1024 * 1024) + b"]}"
    status, refused = post_json(
        workbench.base, "/palettes/import", {"name": "big.json", "data": _b64(big)}
    )
    assert status == 400
    assert refused["code"] in ("palettes.import_too_large", "validation.invalid")
