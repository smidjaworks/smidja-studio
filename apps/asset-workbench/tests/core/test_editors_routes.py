"""Opening an image in another program over HTTP: what is offered, and what a click starts."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import get_json, make_folder, post_json, raw_status

from asset_workbench.features.core.editors import reveal_command


def _render(workbench) -> str:
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 1})
    post_json(workbench.base, "/prompts/save", {})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return made["images"][0]["id"]


def _by_id(workbench) -> dict:
    return {row["id"]: row for row in get_json(workbench.base, "/editors.json")["editors"]}


def test_the_page_is_told_which_editors_were_found_at_startup(workbench):
    rows = _by_id(workbench)
    assert rows["aseprite"]["found"] and rows["photoshop"]["found"]
    assert not rows["clip-studio-paint"]["found"]
    assert rows["aseprite"]["path"] == str(workbench.editors.programs / "Aseprite.exe")


def test_opening_a_render_starts_the_editor_on_a_copy_of_its_file(workbench):
    image = _render(workbench)
    status, answer = post_json(
        workbench.base, "/editors/open", {"editor": "aseprite", "kind": "render", "id": image}
    )
    assert status == 200, answer
    assert answer["editor"] == "Aseprite"
    (argv,) = workbench.editors.launched
    assert argv[0] == str(workbench.editors.programs / "Aseprite.exe")
    copy = Path(argv[1])
    assert copy.is_file() and copy.name == answer["file"] and copy.parent.parent == workbench.home


def test_opening_a_render_that_does_not_exist_is_a_404_and_starts_nothing(workbench):
    status, answer = post_json(
        workbench.base, "/editors/open", {"editor": "aseprite", "kind": "render", "id": "nope"}
    )
    assert status == 404, answer
    assert workbench.editors.launched == []


def test_opening_a_library_image_needs_no_project_open(bare_workbench):
    workbench = bare_workbench
    # A library entry is put there by saving kept renders, which needs a project; here the
    # library is asked about an id it does not hold, which is all a missing project may change.
    status, answer = post_json(
        workbench.base, "/editors/open", {"editor": "aseprite", "kind": "library", "id": "nope"}
    )
    assert status == 404, answer


def test_opening_a_render_with_no_project_open_is_refused(bare_workbench):
    status, answer = post_json(
        bare_workbench.base, "/editors/open", {"editor": "aseprite", "kind": "render", "id": "x"}
    )
    assert status == 409 and answer["message"] == "no project open"


def test_opening_a_kept_render_from_the_library_starts_the_editor(workbench):
    image = _render(workbench)
    keep = {"ids": [image], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200
    (entry,) = get_json(workbench.base, "/library.json")["entries"]
    status, answer = post_json(
        workbench.base,
        "/editors/open",
        {"editor": "photoshop", "kind": "library", "id": entry["id"]},
    )
    assert status == 200, answer
    assert answer["editor"] == "Photoshop" and len(workbench.editors.launched) == 1


def test_opening_a_pick_frame_starts_the_editor_on_that_frame(workbench, tmp_path):
    make_folder(tmp_path / "pics", ["a.png", "b.png", "c.png"])
    status, _ = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(tmp_path / "pics"), "name": "pics"},
    )
    assert status == 200
    status, answer = post_json(
        workbench.base, "/editors/open", {"editor": "aseprite", "kind": "pick", "index": 1}
    )
    assert status == 200, answer
    (argv,) = workbench.editors.launched
    assert Path(argv[1]).name.startswith("frame_001-")


def test_the_page_is_told_which_file_types_each_editor_opens(workbench):
    rows = _by_id(workbench)
    assert ".aseprite" in rows["aseprite"]["opens"] and ".mp4" in rows["photoshop"]["opens"]
    assert ".mp4" not in rows["clip-studio-paint"]["opens"]


def test_opening_a_file_the_editor_does_not_open_is_refused_with_a_code(workbench, tmp_path):
    # Aseprite as the user has it: it opens its own documents only.
    (workbench.home / "editors.yaml").write_text(
        "programs:\n  - name: Aseprite\n    exe: Aseprite.exe\n    opens: [ase, aseprite]\n",
        encoding="utf-8",
    )
    post_json(workbench.base, "/editors/aseprite/scan", {})
    assert _by_id(workbench)["aseprite"]["opens"] == [".ase", ".aseprite"]
    make_folder(tmp_path / "pics", ["a.png"])
    post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(tmp_path / "pics"), "name": "pics"},
    )
    status, answer = post_json(
        workbench.base, "/editors/open", {"editor": "aseprite", "kind": "pick", "index": 0}
    )
    assert status == 400, answer
    assert answer["code"] == "editor.cannot_open"
    assert answer["params"]["name"] == "Aseprite" and answer["params"]["file"].endswith(".png")
    assert workbench.editors.launched == []


def test_a_pick_frame_beyond_the_last_is_a_404(workbench, tmp_path):
    make_folder(tmp_path / "pics", ["a.png"])
    post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(tmp_path / "pics"), "name": "pics"},
    )
    status, _ = post_json(
        workbench.base, "/editors/open", {"editor": "aseprite", "kind": "pick", "index": 5}
    )
    assert status == 404
    assert workbench.editors.launched == []


@pytest.mark.parametrize(
    "body",
    [
        {"editor": "aseprite", "kind": "render"},
        {"editor": "aseprite", "kind": "pick"},
        {"editor": "aseprite", "kind": "elsewhere", "id": "x"},
        {"editor": "aseprite", "kind": "render", "id": "x", "path": "C:/secrets.txt"},
    ],
)
def test_a_request_that_does_not_say_which_image_is_refused(workbench, body):
    status, _ = post_json(workbench.base, "/editors/open", body)
    assert status == 400
    assert workbench.editors.launched == []


def test_an_editor_that_was_not_found_is_a_400_that_says_where_to_set_it(workbench):
    image = _render(workbench)
    status, answer = post_json(
        workbench.base,
        "/editors/open",
        {"editor": "clip-studio-paint", "kind": "render", "id": image},
    )
    assert status == 400
    assert "Clip Studio Paint was not found; set its path in settings" in answer["message"]
    assert workbench.editors.launched == []


def test_an_editor_that_is_not_one_of_the_three_is_a_400(workbench):
    image = _render(workbench)
    status, answer = post_json(
        workbench.base, "/editors/open", {"editor": "notepad", "kind": "render", "id": image}
    )
    assert status == 400 and "no such editor" in answer["message"]


def test_a_path_set_for_an_editor_is_listed_and_used(workbench):
    chosen = workbench.editors.programs / "csp" / "CLIPStudioPaint.exe"
    chosen.parent.mkdir()
    chosen.write_bytes(b"")
    status, answer = post_json(
        workbench.base, "/editors/clip-studio-paint/path", {"path": str(chosen)}
    )
    assert status == 200, answer
    row = next(r for r in answer["editors"] if r["id"] == "clip-studio-paint")
    assert row["found"] and row["source"] == "set" and row["path"] == str(chosen)
    image = _render(workbench)
    status, _ = post_json(
        workbench.base,
        "/editors/open",
        {"editor": "clip-studio-paint", "kind": "render", "id": image},
    )
    assert status == 200 and workbench.editors.launched[0][0] == str(chosen)


def test_a_path_that_is_not_a_file_is_refused_with_what_was_tried(workbench):
    status, answer = post_json(
        workbench.base, "/editors/photoshop/path", {"path": str(workbench.home / "nope.exe")}
    )
    assert status == 400 and "nope.exe is not a file" in answer["message"]


def test_hiding_an_editor_is_remembered(workbench):
    status, answer = post_json(workbench.base, "/editors/aseprite/shown", {"shown": False})
    assert status == 200
    assert _by_id(workbench)["aseprite"]["shown"] is False
    assert next(r for r in answer["editors"] if r["id"] == "aseprite")["shown"] is False


def test_scanning_one_again_reports_what_the_finder_sees_now(workbench):
    workbench.editors.found["clip-studio-paint"] = workbench.editors.programs / "Aseprite.exe"
    status, answer = post_json(workbench.base, "/editors/clip-studio-paint/scan", {})
    assert status == 200
    assert next(r for r in answer["editors"] if r["id"] == "clip-studio-paint")["found"]


def test_a_page_from_another_origin_cannot_start_an_editor(workbench):
    image = _render(workbench)
    status, _ = post_json(
        workbench.base,
        "/editors/open",
        {"editor": "aseprite", "kind": "render", "id": image},
        headers={"Origin": "http://evil.example"},
    )
    assert status == 403
    assert workbench.editors.launched == []
    assert raw_status(workbench.base, "/editors.json", headers={"Host": "evil.example"}) == 403


def test_detecting_one_editor_reports_it_and_leaves_the_others_as_they_were(workbench):
    workbench.editors.found["clip-studio-paint"] = workbench.editors.programs / "Aseprite.exe"
    status, answer = post_json(workbench.base, "/editors/clip-studio-paint/scan", {})
    assert status == 200
    rows = {r["id"]: r for r in answer["editors"]}
    assert rows["clip-studio-paint"]["found"] and rows["aseprite"]["found"]


def test_detecting_an_editor_that_is_not_one_of_the_three_is_a_400(workbench):
    status, _ = post_json(workbench.base, "/editors/nonesuch/scan", {})
    assert status == 400


def test_revealing_a_render_shows_its_own_file_in_the_file_manager(workbench):
    image = _render(workbench)
    status, answer = post_json(workbench.base, "/editors/reveal", {"kind": "render", "id": image})
    assert status == 200, answer
    shown = Path(answer["folder"]) / answer["file"]
    assert shown.is_file()
    assert workbench.editors.launched == [reveal_command(shown)]


def test_revealing_a_library_image_that_does_not_exist_is_a_404(bare_workbench):
    status, answer = post_json(
        bare_workbench.base, "/editors/reveal", {"kind": "library", "id": "nope"}
    )
    assert status == 404, answer
    assert bare_workbench.editors.launched == []
