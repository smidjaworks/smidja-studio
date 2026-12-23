"""The programs the user adds in editors.yaml, and the directories they ask to have searched."""

from __future__ import annotations

from pathlib import Path

import pytest

from asset_workbench.features.core.editors import (
    ANY,
    PICTURES,
    EditorService,
    builtin,
    find,
    read_config,
)
from asset_workbench.platforms import for_name

# Where Windows installs programs: these finds read Program Files, on any system.
WINDOWS = for_name("win32")
BY_ID = {spec.id: spec for spec in builtin(WINDOWS)}


def _exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    return path


def _nowhere(_exe_name: str):
    return None


def _service(tmp_path, yaml_text=None, launched=None):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    if yaml_text is not None:
        (home / "editors.yaml").write_text(yaml_text, encoding="utf-8")
    launched = [] if launched is None else launched
    service = EditorService(home / "editors.json", launcher=launched.append, platform=WINDOWS)
    return service, launched


def test_a_starter_file_is_left_to_edit_and_declares_nothing(tmp_path):
    service, _ = _service(tmp_path)
    assert service.config.is_file()
    assert read_config(service.config) == ([], [], [])


def test_a_program_in_the_yaml_joins_the_built_in_ones(tmp_path):
    service, _ = _service(tmp_path, "programs:\n  - name: Affinity Photo\n    exe: Photo.exe\n")
    rows = {row["id"]: row for row in service.listing()}
    assert set(rows) == set(BY_ID) | {"affinity-photo"}
    assert rows["affinity-photo"]["builtin"] is False and rows["affinity-photo"]["mark"] == "Ap"


def test_a_program_in_the_yaml_is_found_in_its_own_directory(tmp_path):
    root = tmp_path / "pf"
    exe = _exe(root / "Affinity" / "Photo 2" / "Photo.exe")
    spec = read_config_from(
        tmp_path,
        "programs:\n  - name: Affinity\n    exe: Photo.exe\n    search_dirs: ['Affinity/Photo*']\n",
    )
    assert (
        find(spec, {"ProgramFiles": str(root)}, which=_nowhere, app_path=_nowhere, platform=WINDOWS)
        == exe
    )


def read_config_from(tmp_path, text):
    path = tmp_path / "editors.yaml"
    path.write_text(text, encoding="utf-8")
    programs, _, problems = read_config(path)
    assert problems == []
    return programs[0]


def test_a_search_directory_of_the_yaml_is_looked_in_for_every_program(tmp_path):
    tools = tmp_path / "tools"
    exe = _exe(tools / "Krita 5" / "bin" / "krita.exe")
    assert (
        find(
            BY_ID["krita"],
            {},
            which=_nowhere,
            app_path=_nowhere,
            platform=WINDOWS,
            extra_dirs=[str(tools)],
        )
        == exe
    )


def test_a_search_directory_holding_the_program_directly_is_enough(tmp_path):
    exe = _exe(tmp_path / "tools" / "Aseprite.exe")
    assert (
        find(
            BY_ID["aseprite"],
            {},
            which=_nowhere,
            app_path=_nowhere,
            platform=WINDOWS,
            extra_dirs=[str(tmp_path / "tools")],
        )
        == exe
    )


def test_an_entry_ending_in_exe_is_a_whole_file_glob(tmp_path):
    exe = _exe(tmp_path / "CELSYS" / "CLIP STUDIO 1.5" / "CLIP STUDIO" / "CLIPStudio.exe")
    assert (
        find(
            BY_ID["clip-studio-paint"],
            {"ProgramFiles": str(tmp_path)},
            which=_nowhere,
            app_path=_nowhere,
            platform=WINDOWS,
        )
        == exe
    )


def test_a_program_with_a_built_in_id_replaces_it(tmp_path):
    service, _ = _service(tmp_path, "programs:\n  - name: GIMP\n    exe: other.exe\n    mark: Xx\n")
    row = next(r for r in service.listing() if r["id"] == "gimp")
    assert row["mark"] == "Xx" and row["builtin"] is False
    assert len(service.listing()) == len(BY_ID)


def test_what_cannot_be_read_is_reported_and_the_rest_still_works(tmp_path):
    text = "programs:\n  - name: Fine\n    exe: fine.exe\n  - name: NoExe\n  - just text\n"
    service, _ = _service(tmp_path, text)
    assert "fine" in {r["id"] for r in service.listing()}
    assert len(service.settings()["problems"]) == 2


def test_yaml_that_does_not_parse_leaves_the_built_in_programs(tmp_path):
    service, _ = _service(tmp_path, "programs: [unclosed\n")
    assert {r["id"] for r in service.listing()} == set(BY_ID)
    assert "not valid yaml" in service.settings()["problems"][0]


def test_editing_the_yaml_applies_on_the_next_scan(tmp_path):
    service, _ = _service(tmp_path)
    service.config.write_text("programs:\n  - name: Late\n    exe: late.exe\n", encoding="utf-8")
    assert "late" in {r["id"] for r in service.scan()}


def test_the_arguments_template_decides_the_command(tmp_path):
    program = _exe(tmp_path / "late.exe")
    text = "programs:\n  - name: Late\n    exe: late.exe\n    args: ['--open', '{file}']\n"
    service, launched = _service(tmp_path, text)
    service.set_path("late", str(program))
    source = _exe(tmp_path / "a.png")
    service.open("late", source)
    argv = launched[0]
    assert argv[0] == str(program) and argv[1] == "--open" and argv[2].endswith(".png")


def test_a_program_that_says_nothing_of_what_it_opens_is_offered_for_pictures(tmp_path):
    spec = read_config_from(tmp_path, "programs:\n  - name: Late\n    exe: late.exe\n")
    assert spec.accepts == PICTURES
    assert spec.can_open("a.webp") and not spec.can_open("a.mp4")


def test_opens_takes_extensions_with_or_without_the_dot(tmp_path):
    text = "programs:\n  - name: Cut\n    exe: cut.exe\n    opens: [mp4, .MOV, '*.webm', mp4]\n"
    spec = read_config_from(tmp_path, text)
    assert spec.accepts == (".mp4", ".mov", ".webm")
    assert spec.can_open("clip.MP4") and not spec.can_open("still.png")


def test_a_star_in_opens_is_any_file(tmp_path):
    text = "programs:\n  - name: Any\n    exe: any.exe\n    opens: ['*']\n"
    spec = read_config_from(tmp_path, text)
    assert spec.accepts == (ANY,) and spec.can_open("notes") and spec.can_open("song.flac")


@pytest.mark.parametrize("opens", ["png", "[png, 'not one']", "[3]", "['a/b']"])
def test_opens_that_is_not_a_list_of_extensions_skips_the_program_and_says_so(tmp_path, opens):
    path = tmp_path / "editors.yaml"
    path.write_text(
        f"programs:\n  - name: Bad\n    exe: bad.exe\n    opens: {opens}\n", encoding="utf-8"
    )
    programs, _, problems = read_config(path)
    assert programs == []
    assert problems == ['Bad: opens must be a list of extensions (png, jpg) or "*"']


def test_a_program_replacing_a_built_in_keeps_its_list_unless_it_gives_one(tmp_path):
    kept, _ = _service(tmp_path, "programs:\n  - name: Krita\n    exe: krita.exe\n")
    assert _row(kept, "krita")["opens"] == list(BY_ID["krita"].accepts)
    text = "programs:\n  - name: Krita\n    exe: krita.exe\n    opens: [kra]\n"
    own, _ = _service(tmp_path, text)
    assert _row(own, "krita")["opens"] == [".kra"]


def test_the_listing_says_what_a_program_from_the_yaml_opens(tmp_path):
    service, _ = _service(tmp_path, "programs:\n  - name: Late\n    exe: late.exe\n")
    assert _row(service, "late")["opens"] == list(PICTURES)


def _row(service, editor_id):
    return {row["id"]: row for row in service.listing()}[editor_id]
