"""Finding the other programs an image can be opened in, and starting one on a copy."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from asset_workbench.features.core.editors import (
    BY_ID,
    KEEP_COPIES,
    EditorService,
    find,
    reveal_command,
)


def _exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    return path


def _nowhere(_exe_name: str):
    return None


def test_an_editor_is_found_in_the_folder_its_installer_uses(tmp_path):
    exe = _exe(tmp_path / "Adobe" / "Adobe Photoshop 2026" / "Photoshop.exe")
    found = find(
        BY_ID["photoshop"], {"ProgramFiles": str(tmp_path)}, which=_nowhere, app_path=_nowhere
    )
    assert found == exe


@pytest.mark.parametrize("name", ["ProgramFiles", "PROGRAMFILES", "PROGRAMW6432"])
def test_clip_studio_paint_is_found_under_a_versioned_celsys_folder(tmp_path, name):
    exe = _exe(
        tmp_path / "CELSYS" / "CLIP STUDIO 1.5" / "CLIP STUDIO PAINT" / "CLIPStudioPaint.exe"
    )
    found = find(
        BY_ID["clip-studio-paint"], {name: str(tmp_path)}, which=_nowhere, app_path=_nowhere
    )
    assert found == exe


def test_clip_studio_alone_is_found_when_the_paint_program_is_missing(tmp_path):
    exe = _exe(tmp_path / "CELSYS" / "CLIP STUDIO 1.5" / "CLIP STUDIO" / "CLIPStudio.exe")
    found = find(
        BY_ID["clip-studio-paint"],
        {"ProgramFiles": str(tmp_path)},
        which=_nowhere,
        app_path=_nowhere,
    )
    assert found == exe


def test_the_real_environment_is_searched_whatever_case_its_names_come_in(tmp_path, monkeypatch):
    exe = _exe(
        tmp_path / "CELSYS" / "CLIP STUDIO 1.5" / "CLIP STUDIO PAINT" / "CLIPStudioPaint.exe"
    )
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    assert find(BY_ID["clip-studio-paint"], which=_nowhere, app_path=_nowhere) == exe


def test_the_newest_of_several_installed_versions_is_the_one_found(tmp_path):
    _exe(tmp_path / "Adobe" / "Adobe Photoshop 2024" / "Photoshop.exe")
    newest = _exe(tmp_path / "Adobe" / "Adobe Photoshop 2026" / "Photoshop.exe")
    found = find(
        BY_ID["photoshop"], {"ProgramFiles": str(tmp_path)}, which=_nowhere, app_path=_nowhere
    )
    assert found == newest


def test_aseprite_is_found_in_a_steam_library_the_default_install_does_not_hold(tmp_path):
    steam = tmp_path / "pf" / "Steam" / "steamapps"
    steam.mkdir(parents=True)
    library = tmp_path / "games"
    exe = _exe(library / "steamapps" / "common" / "Aseprite" / "Aseprite.exe")
    (steam / "libraryfolders.vdf").write_text(
        '"libraryfolders" { "0" { "path" "' + str(library).replace("\\", "\\\\") + '" } }',
        encoding="utf-8",
    )
    found = find(
        BY_ID["aseprite"], {"ProgramFiles": str(tmp_path / "pf")}, which=_nowhere, app_path=_nowhere
    )
    assert found == exe


def test_an_editor_on_path_is_found_when_no_folder_holds_it(tmp_path):
    exe = _exe(tmp_path / "bin" / "Aseprite.exe")
    found = find(BY_ID["aseprite"], {}, which=lambda name: str(exe), app_path=_nowhere)
    assert found == exe


def test_an_editor_that_is_not_installed_is_not_found(tmp_path):
    assert (
        find(
            BY_ID["clip-studio-paint"],
            {"ProgramFiles": str(tmp_path)},
            which=_nowhere,
            app_path=_nowhere,
        )
        is None
    )


def _service(tmp_path, found=None, launched=None):
    launched = [] if launched is None else launched
    return EditorService(
        tmp_path / "home" / "editors.json",
        finder=lambda: dict(found or {}),
        launcher=launched.append,
    ), launched


def test_the_listing_names_every_editor_and_says_which_were_found(tmp_path):
    ase = _exe(tmp_path / "Aseprite.exe")
    service, _ = _service(tmp_path, {"aseprite": ase})
    rows = {row["id"]: row for row in service.listing()}
    assert set(rows) == set(BY_ID)
    assert rows["aseprite"]["mark"] == "As" and rows["aseprite"]["builtin"] is True
    assert rows["aseprite"]["found"] and rows["aseprite"]["source"] == "found"
    assert not rows["photoshop"]["found"] and rows["photoshop"]["path"] is None
    assert rows["aseprite"]["shown"] is True


def test_scanning_again_picks_up_an_editor_installed_since_startup(tmp_path):
    found: dict = {}
    service, _ = _service(tmp_path, found)
    assert not any(row["found"] for row in service.listing())
    found["aseprite"] = _exe(tmp_path / "Aseprite.exe")
    service._finder = lambda: dict(found)
    assert [row["id"] for row in service.scan() if row["found"]] == ["aseprite"]


@pytest.mark.windows
@pytest.mark.skipif(sys.platform != "win32", reason="only Windows insists on .exe")
def test_a_path_that_is_not_a_program_is_refused(tmp_path):
    service, _ = _service(tmp_path)
    notes = tmp_path / "notes.txt"
    notes.write_text("hi")
    with pytest.raises(ValueError, match="not a program"):
        service.set_path("aseprite", str(notes))


def test_a_path_that_does_not_exist_is_refused_and_nothing_is_kept(tmp_path):
    service, _ = _service(tmp_path)
    with pytest.raises(ValueError, match="is not a file"):
        service.set_path("aseprite", str(tmp_path / "nope.exe"))
    assert not service.path.exists()


def test_a_path_set_by_hand_wins_over_the_one_found_and_survives_a_restart(tmp_path):
    found = _exe(tmp_path / "found" / "Aseprite.exe")
    chosen = _exe(tmp_path / "mine" / "Aseprite.exe")
    service, _ = _service(tmp_path, {"aseprite": found})
    service.set_path("aseprite", str(chosen))
    again, _ = _service(tmp_path, {"aseprite": found})
    row = next(r for r in again.listing() if r["id"] == "aseprite")
    assert row["path"] == str(chosen) and row["source"] == "set"
    again.set_path("aseprite", None)
    assert next(r for r in again.listing() if r["id"] == "aseprite")["path"] == str(found)


def test_a_path_set_by_hand_that_has_since_gone_falls_back_to_the_one_found(tmp_path):
    found = _exe(tmp_path / "found" / "Aseprite.exe")
    chosen = _exe(tmp_path / "mine" / "Aseprite.exe")
    service, _ = _service(tmp_path, {"aseprite": found})
    service.set_path("aseprite", str(chosen))
    chosen.unlink()
    row = next(r for r in service.listing() if r["id"] == "aseprite")
    assert row["path"] == str(found) and row["set_path"] == str(chosen)


def test_an_editor_can_be_hidden_and_shown_again(tmp_path):
    service, _ = _service(tmp_path, {"aseprite": _exe(tmp_path / "Aseprite.exe")})
    service.set_shown("aseprite", False)
    assert next(r for r in service.listing() if r["id"] == "aseprite")["shown"] is False
    service.set_shown("aseprite", True)
    assert next(r for r in service.listing() if r["id"] == "aseprite")["shown"] is True


def test_opening_starts_the_editor_on_a_copy_and_leaves_the_original_alone(tmp_path):
    ase = _exe(tmp_path / "Aseprite.exe")
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    service, launched = _service(tmp_path, {"aseprite": ase})
    answer = service.open("aseprite", image)
    (argv,) = launched
    assert argv[0] == str(ase)
    copy = Path(argv[1])
    assert copy != image and copy.parent == service.copies
    assert copy.read_bytes() == b"pixels" and copy.suffix == ".png"
    assert answer["editor"] == "Aseprite" and answer["file"] == copy.name
    copy.write_bytes(b"edited")
    assert image.read_bytes() == b"pixels"


def test_each_opening_gets_its_own_copy(tmp_path):
    service, launched = _service(tmp_path, {"aseprite": _exe(tmp_path / "Aseprite.exe")})
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    service.open("aseprite", image)
    service.open("aseprite", image)
    assert launched[0][1] != launched[1][1]


def test_opening_an_editor_that_was_not_found_says_where_to_set_it(tmp_path):
    service, launched = _service(tmp_path)
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    with pytest.raises(ValueError, match="Photoshop was not found; set its path in settings"):
        service.open("photoshop", image)
    assert launched == []


def test_opening_a_file_that_has_gone_copies_nothing_and_starts_nothing(tmp_path):
    service, launched = _service(tmp_path, {"aseprite": _exe(tmp_path / "Aseprite.exe")})
    with pytest.raises(FileNotFoundError):
        service.open("aseprite", tmp_path / "gone.png")
    assert launched == [] and not service.copies.exists()


def test_an_editor_that_will_not_start_leaves_no_copy_behind(tmp_path):
    def broken(argv):
        raise OSError("access denied")

    service = EditorService(
        tmp_path / "home" / "editors.json",
        finder=lambda: {"aseprite": _exe(tmp_path / "Aseprite.exe")},
        launcher=broken,
    )
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    with pytest.raises(OSError, match="could not start Aseprite: access denied"):
        service.open("aseprite", image)
    assert list(service.copies.iterdir()) == []


def test_only_the_newest_copies_are_kept(tmp_path):
    service, _ = _service(tmp_path, {"aseprite": _exe(tmp_path / "Aseprite.exe")})
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    for _ in range(KEEP_COPIES + 5):
        service.open("aseprite", image)
    assert len(list(service.copies.iterdir())) == KEEP_COPIES


def test_a_damaged_choices_file_is_read_as_no_choices(tmp_path):
    service, _ = _service(tmp_path)
    service.path.parent.mkdir(parents=True, exist_ok=True)
    service.path.write_text("{not json", encoding="utf-8")
    assert all(row["shown"] for row in service.listing())


def test_detecting_one_editor_leaves_what_was_found_for_the_others_alone(tmp_path):
    ase = _exe(tmp_path / "Aseprite.exe")
    found: dict = {"aseprite": ase}
    service, _ = _service(tmp_path, found)
    found["photoshop"] = _exe(tmp_path / "Photoshop.exe")
    del found["aseprite"]
    service._finder = lambda: dict(found)
    rows = {row["id"]: row for row in service.scan_one("photoshop")}
    assert rows["photoshop"]["found"]
    assert rows["aseprite"]["found"], "only photoshop was looked for"


def test_detecting_one_editor_that_is_no_longer_installed_says_so(tmp_path):
    ase = _exe(tmp_path / "Aseprite.exe")
    service, _ = _service(tmp_path, {"aseprite": ase})
    service._finder = dict
    assert not next(r for r in service.scan_one("aseprite") if r["id"] == "aseprite")["found"]


def test_detecting_one_editor_keeps_a_path_set_by_hand(tmp_path):
    chosen = _exe(tmp_path / "mine" / "Aseprite.exe")
    service, _ = _service(tmp_path)
    service.set_path("aseprite", str(chosen))
    row = next(r for r in service.scan_one("aseprite") if r["id"] == "aseprite")
    assert row["path"] == str(chosen) and row["source"] == "set"


def test_detecting_an_editor_that_is_not_one_of_the_three_is_refused(tmp_path):
    service, _ = _service(tmp_path)
    with pytest.raises(ValueError, match="no such editor"):
        service.scan_one("nonesuch")


def test_every_built_in_editor_says_which_file_types_it_opens(tmp_path):
    rows = {row["id"]: row for row in _service(tmp_path)[0].listing()}
    for row in rows.values():
        assert row["opens"] and all(ext.startswith(".") for ext in row["opens"])
        assert ".png" in row["opens"]
    assert ".mp4" in rows["photoshop"]["opens"]
    assert ".mp4" not in rows["clip-studio-paint"]["opens"]
    assert ".aseprite" in rows["aseprite"]["opens"] and ".psd" not in rows["paint-net"]["opens"]


def test_an_editor_opens_a_file_by_its_extension_whatever_its_case():
    assert BY_ID["aseprite"].can_open("C:/renders/Fox.PNG")
    assert not BY_ID["aseprite"].can_open("fox.mp4")
    assert not BY_ID["krita"].can_open("no-extension")


@pytest.mark.parametrize("name", ["clip.mp4", "song.wav"])
def test_opening_a_file_the_editor_does_not_open_is_refused_and_starts_nothing(tmp_path, name):
    service, launched = _service(
        tmp_path, {"clip-studio-paint": _exe(tmp_path / "CLIPStudioPaint.exe")}
    )
    clip = tmp_path / name
    clip.write_bytes(b"frames")
    with pytest.raises(ValueError, match=f"Clip Studio Paint does not open {name}") as refused:
        service.open("clip-studio-paint", clip)
    assert refused.value.code == "editor.cannot_open"
    assert refused.value.params == {"name": "Clip Studio Paint", "file": name}
    assert launched == [] and not service.copies.exists()


def test_revealing_shows_the_file_itself_in_the_file_manager(tmp_path):
    service, launched = _service(tmp_path)
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    answer = service.reveal(image)
    assert launched == [reveal_command(image)]
    assert answer == {"file": "render.png", "folder": str(tmp_path)}
    assert not service.copies.exists()  # no copy: it is the file itself that is shown


def test_the_file_manager_selects_the_file_where_it_can():
    path = Path("C:/a b/c.png")
    # One command line, the path always quoted: Explorer splits on a comma as on a space.
    assert reveal_command(path, "win32") == f'explorer /select,"{path}"'
    comma = Path("C:/g/hero,idle.png")
    assert reveal_command(comma, "win32") == f'explorer /select,"{comma}"'
    assert reveal_command(path, "darwin") == ["open", "-R", str(path)]
    assert reveal_command(path, "linux") == ["xdg-open", str(path.parent)]


def test_a_missing_file_manager_is_not_said_as_a_missing_file(tmp_path):
    def no_file_manager(argv: list[str] | str) -> None:
        raise FileNotFoundError("xdg-open")

    service = EditorService(tmp_path / "editors.json", finder=dict, launcher=no_file_manager)
    image = tmp_path / "render.png"
    image.write_bytes(b"pixels")
    with pytest.raises(OSError, match=r"could not show render.png") as refused:
        service.reveal(image)
    assert not isinstance(refused.value, FileNotFoundError)  # a 500, not the image's 404


def test_revealing_a_file_that_has_gone_starts_nothing(tmp_path):
    service, launched = _service(tmp_path)
    with pytest.raises(FileNotFoundError):
        service.reveal(tmp_path / "gone.png")
    assert launched == []
