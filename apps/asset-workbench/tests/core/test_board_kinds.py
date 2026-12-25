"""Every board item kind is one record in board.py (what it keeps, its name, its line for a model,
its markdown, whether it shows a picture file), and the page's kinds.tsx knows the same kinds."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from asset_workbench import board

KINDS_TSX = Path(board.__file__).parent / "ui" / "static" / "panels" / "board" / "kinds.tsx"


def _page_kinds() -> list[str]:
    text = KINDS_TSX.read_text(encoding="utf-8")
    body = text[text.index("export const KINDS = {") :]
    return re.findall(r"^  ([a-z]+): \{", body, re.M)


@pytest.mark.page
def test_the_server_and_the_page_know_the_same_kinds():
    assert sorted(board.KINDS) == sorted(_page_kinds())


def test_a_thing_is_named_as_the_page_names_it():
    assert board.name_of({"kind": "note", "text": "# Fox\nmore"}) == "Fox"
    assert board.name_of({"kind": "note", "text": "", "page": True}) == "untitled page"
    assert board.name_of({"kind": "swatch", "colours": ["#fff"]}) == "1 colour"
    assert board.name_of({"kind": "swatch", "colours": ["#fff", "#000"]}) == "2 colours"
    assert board.name_of({"kind": "picture", "name": ""}) == "picture"
    assert board.name_of({"kind": "ink"}) == "drawing"
    assert board.name_of({"kind": "group", "name": "Later"}) == "Later"
    assert board.name_of({"kind": "sound", "name": ""}) == "sound"
    assert board.name_of({"kind": "sound", "name": "footsteps"}) == "footsteps"
    assert board.name_of({"kind": "character", "name": ""}) == "character"
    assert board.name_of({"kind": "character", "name": "Ember"}) == "Ember"
    assert board.name_of(None) == "?"


def test_a_model_reads_what_a_moving_picture_is():
    def line(**source):
        picture = {"kind": "picture", "id": "p3", "name": "Ember idle", "source": source}
        return board.model_line(board.clean({"items": [picture]})["items"][0])

    assert line(kind="library", ref="e1") == 'picture p3: "Ember idle"'
    assert (
        line(kind="library", ref="e1", media="animation") == 'picture p3: "Ember idle" (animation)'
    )
    assert line(kind="library", ref="e1", media="sheet") == 'picture p3: "Ember idle" (sheet)'
    assert (
        line(kind="library", ref="e1", media="sheet", anim="idle")
        == 'picture p3: "Ember idle" (sheet, animation idle)'
    )


def test_a_model_reads_a_sound_by_its_name():
    sound = {"kind": "sound", "id": "s2", "name": "footsteps on leaves"}
    source = {"kind": "library", "ref": "t1"}
    (kept,) = board.clean({"items": [{**sound, "source": source}]})["items"]
    assert board.model_line(kept) == 'sound s2: "footsteps on leaves"'
    assert board.markdown_block(kept, {}) == "Sound: footsteps on leaves"


def test_a_model_reads_a_characters_card_by_its_name_and_its_catalog_id():
    card = {"kind": "character", "id": "c3", "ref": "12", "name": "Ember"}
    (kept,) = board.clean({"items": [card]})["items"]
    assert board.model_line(kept) == 'character c3: "Ember" (catalog 12)'
    assert board.markdown_block(kept, {}) == "Character: Ember"


def test_only_a_picture_carries_a_file_and_only_a_group_holds_others():
    assert [k for k in board.KINDS if board.is_pictured({"kind": k})] == ["picture"]
    assert {"group"} == board.CONTAINERS
