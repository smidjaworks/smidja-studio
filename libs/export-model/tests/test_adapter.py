import pytest

from export_model import Adapter, Registry, SheetWriter, SoundWriter


def _writer(suffix: str) -> SheetWriter:
    return SheetWriter(
        file_of=lambda sheet: sheet.rsplit(".", 1)[0] + suffix,
        render=lambda sheet, **_: suffix,
    )


def _registry() -> Registry:
    return Registry(
        [
            Adapter("godot", "Godot 4", sheet=_writer(".tres")),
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


def test_an_engine_may_describe_a_sound_and_no_sheet():
    sound = SoundWriter(file_of=lambda name: f"{name}.bank", render=lambda sound: sound["name"])
    registry = Registry([Adapter("bank", "Sound bank", sound=sound), Adapter("plain", "None")])
    assert registry.names("sound") == ("bank",) and registry.names("sheet") == ()
    writer = registry.writer("bank", "sound")
    assert writer.file_of("jump") == "jump.bank"
    assert writer.render({"name": "jump", "takes": ["jump_1.wav"], "loop": False}) == "jump"


def test_two_adapters_of_one_name_are_refused():
    with pytest.raises(ValueError, match="godot"):
        Registry([Adapter("godot", "a"), Adapter("godot", "b")])
