import pytest

from export_model import Adapter, Registry, SheetWriter


def _writer(suffix: str) -> SheetWriter:
    return SheetWriter(
        file_of=lambda sheet: sheet.rsplit(".", 1)[0] + suffix,
        render=lambda sheet, **_: suffix,
    )


def _registry() -> Registry:
    return Registry(
        [
            Adapter("godot", "Godot 4", sheet=_writer(".tres"), recognises=lambda root: True),
            Adapter("plain", "No engine file"),
            Adapter("unity", "Unity", sheet=_writer(".meta")),
        ]
    )


def test_a_registry_keeps_its_order_and_names_who_writes_a_kind():
    registry = _registry()
    assert registry.names() == ("godot", "plain", "unity")
    assert registry.names("sheet") == ("godot", "unity")
    assert "plain" in registry and "unreal" not in registry
    assert registry["unity"].label == "Unity"


def test_a_writer_is_found_by_name_or_refused_with_the_choices():
    registry = _registry()
    assert registry.writer("godot", "sheet").file_of("fox.png") == "fox.tres"
    with pytest.raises(ValueError, match="godot, unity"):
        registry.writer("plain", "sheet")
    with pytest.raises(ValueError, match="kind"):
        registry.writer("godot", "song")


def test_two_adapters_of_one_name_are_refused():
    with pytest.raises(ValueError, match="godot"):
        Registry([Adapter("godot", "a"), Adapter("godot", "b")])


def test_a_folder_is_recognised_by_the_adapters_that_know_it(tmp_path):
    assert [a.name for a in _registry().recognising(tmp_path)] == ["godot"]
