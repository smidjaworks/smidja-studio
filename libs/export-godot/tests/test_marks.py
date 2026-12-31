"""What a host says of a file, as Godot metadata on the resource or the scene's root."""

from pathlib import Path

import pytest

from export_godot import ADAPTER, read_mark, with_mark

GOLDEN = Path(__file__).parent / "golden"
VALUES = {"game": "a1b2", "kind": "sheet"}
WRITTEN = 'metadata/forge = {\n"game": "a1b2",\n"kind": "sheet"\n}'


@pytest.mark.parametrize("name", ["fox.tres", "jump.tres"])
def test_a_file_carries_the_mark_and_nothing_else_changes(name):
    text = (GOLDEN / name).read_text(encoding="utf-8")

    marked = with_mark(text, "forge", VALUES)

    assert read_mark(text, "forge") == {} and read_mark(marked, "forge") == VALUES
    assert marked.replace("\n" + WRITTEN, "") == text


def test_a_scene_carries_it_on_its_root_node():
    text = (
        '[gd_scene format=3]\n\n[node name="Cave" type="Node2D"]\n\n[node name="Sky" parent="."]\n'
    )
    lines = with_mark(text, "forge", VALUES).splitlines()
    root = next(i for i, line in enumerate(lines) if line.startswith("[node "))
    assert lines[root + 1] == "metadata/forge = {"


def test_a_mark_godot_saved_again_is_read():
    text = '[resource]\nmetadata/_x = 1\nmetadata/forge = {\n"game": "a}\\"b",\n"n": 2\n}\n'
    assert read_mark(text, "forge") == {"game": 'a}"b'}


def test_a_file_with_no_place_for_it_is_as_it_was():
    assert with_mark("nothing here", "forge", VALUES) == "nothing here"
    assert ADAPTER.marks is not None and ADAPTER.marks.read("", "forge") == {}
