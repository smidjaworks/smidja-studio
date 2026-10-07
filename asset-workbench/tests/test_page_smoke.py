"""The real page, in a real browser: sprite-workbench's pages mounted in the shell.

Everything else here checks the server over HTTP. This loads the page in a
headless Chrome (or Edge, or Chromium) and reads back what it rendered, which is
the only way to know the import map, the scoped stylesheet and the mounted pages
work together. Skipped when no such browser is installed.
"""

from __future__ import annotations

import re
import subprocess

import pytest

from browser import Page, find_browser
from conftest import get_json, post_json

BROWSER = find_browser()
pytestmark = pytest.mark.skipif(BROWSER is None, reason="no Chrome, Edge or Chromium to drive")


def render_page(workbench, tmp_path, stage: str) -> tuple[str, list[str]]:
    done = subprocess.run(
        [
            BROWSER, "--headless=new", "--disable-gpu", "--no-sandbox",
            f"--user-data-dir={tmp_path / 'profile'}", "--enable-logging=stderr", "--v=0",
            "--virtual-time-budget=9000", "--dump-dom", f"{workbench.base}/?stage={stage}",
        ],
        capture_output=True, text=True, timeout=120,
    )
    console = [line for line in done.stderr.splitlines() if "CONSOLE" in line]
    return done.stdout, console


@pytest.fixture()
def built(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:3]]
    status, _ = post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert status == 200
    return workbench


def test_the_pick_page_mounts_in_the_shell_with_its_frames(built, tmp_path):
    dom, console = render_page(built, tmp_path, "pick")

    assert console == []
    assert 'class="project build-scope"' in dom
    assert "pick candidates" in dom
    assert len(re.findall(r'<img[^>]+/build/pick/thumb/', dom)) == 3
    # The shell around it: both halves of the chain, the seam, the set bar and the pinned library tab.
    for needle in ("step-group make", "step-group build", "step-seam", "setbar-select", "library-tab"):
        assert needle in dom, needle


@pytest.mark.parametrize("stage, title", [("pack", "pack sheet"), ("animate", "build animation")])
def test_the_other_build_pages_mount_too(built, tmp_path, stage, title):
    dom, console = render_page(built, tmp_path, stage)

    assert console == []
    assert title in dom


def test_the_edit_page_mounts_with_its_filmstrip(built, tmp_path):
    dom, console = render_page(built, tmp_path, "edit")

    assert console == []
    assert "filmstrip" in dom
    assert len(re.findall(r'<img[^>]+/build/edit/source/', dom)) >= 3


def test_with_no_frame_set_the_build_steps_open_a_start_page(workbench, tmp_path):
    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=pick")
        page.wait_for("!!document.querySelector('.start-build')", what="the start page")
        text = page.text()
        for door in ("from a folder of images", "from a video", "from your renders"):
            assert door in text, door
        # No step is locked: the build half can be entered with nothing made first.
        assert page.eval("[...document.querySelectorAll('.step')].filter(b => /pick|edit|pack|animate/.test(b.innerText)).every(b => !b.disabled)")
        assert page.console == []


def test_a_person_can_start_the_build_half_from_a_folder_of_images(workbench, tmp_path):
    from PIL import Image

    pics = tmp_path / "pics"
    pics.mkdir()
    for n in (1, 2, 10):
        Image.new("RGB", (16, 16), (n * 20, 50, 50)).save(pics / f"walk_{n}.png")

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=pick")
        page.wait_for("!!document.querySelector('.start-build')", what="the start page")
        page.click(".start-doors .btn", 0)  # from a folder of images
        page.wait_for("!!document.querySelector('.dialog.wide')", what="the import sheet")
        page.type_into(".dialog.wide input[aria-label='path']", str(pics))
        page.eval(
            "document.querySelector(\".dialog.wide input[aria-label='path']\")"
            ".dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}))"
        )
        page.wait_for(f"document.querySelector(\".dialog.wide input[aria-label='frame set name']\").value === 'pics'", what="the suggested name")
        page.click(".dialog-footer .btn.filled")

        page.wait_for("!!document.querySelector('.build-scope .stage-title')", what="the pick page")
        assert page.eval("document.querySelector('.setbar-select').value") == "pics"
        page.wait_for(
            "document.querySelectorAll('.build-scope img[src*=\"/build/pick/thumb/\"]').length === 3",
            what="the three thumbnails",
        )
        assert page.console == []

    assert [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]] == ["pics"]


def rendered(workbench) -> list[str]:
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, result = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in result["images"]]


def test_a_person_can_select_renders_build_a_set_and_land_on_pick(workbench, tmp_path):
    rendered(workbench)

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=gallery")
        page.click(".gallery-tile .sel-box", 0)
        page.click(".gallery-tile .sel-box", 1)
        page.click(".gallery-tile .sel-box", 2)
        page.click(".bulk-build")

        page.wait_for("!!document.querySelector('.dialog.wide')", what="the build sheet")
        assert "build sprites from 3 images" in page.text()
        page.type_into(".dialog.wide input[aria-label='frame set name']", "deer-walk")
        page.click(".dialog-footer .btn.filled")

        # It lands on pick, with the new set in the bar and its three frames.
        page.wait_for("!!document.querySelector('.build-scope .stage-title')", what="the pick page")
        assert "pick candidates" in page.text()
        assert page.eval("document.querySelector('.setbar-select').value") == "deer-walk"
        page.wait_for(
            "document.querySelectorAll('.build-scope img[src*=\"/build/pick/thumb/\"]').length === 3",
            what="the three thumbnails",
        )
        assert page.eval("document.querySelector('.step.on').innerText.trim()").endswith("pick")
        assert page.console == []

    assert [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]] == ["deer-walk"]


def test_the_sheet_refuses_a_taken_name_until_add_or_replace_is_chosen(workbench, tmp_path):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "frames"})

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=gallery")
        page.click(".gallery-tile .sel-box", 0)
        page.click(".gallery-tile .sel-box", 2)
        page.click(".bulk-build")
        page.wait_for("!!document.querySelector('.dialog.wide')", what="the build sheet")

        # The suggestion steps past the taken name; typing the taken one is blocked.
        name = ".dialog.wide input[aria-label='frame set name']"
        page.wait_for(f"document.querySelector(\"{name}\").value !== ''", what="the suggested name")
        assert page.eval(f"document.querySelector(\"{name}\").value") == "frames-2"
        page.type_into(".dialog.wide input[aria-label='frame set name']", "frames")
        page.wait_for("document.querySelector('.handoff-free').innerText === 'taken'", what="the taken mark")
        assert page.eval("document.querySelector('.dialog-footer .btn.filled').disabled") is True
        assert "that name is taken" in page.text()

        page.click(".handoff-side .fchip", 1)  # add to it
        page.wait_for("!document.querySelector('.dialog-footer .btn.filled').disabled", what="build enabled")
        assert page.console == []


def built_and_saved(workbench) -> None:
    ids = rendered(workbench)[:3]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    assert post_json(workbench.base, "/build/animate/save", {"format": "gif", "fps": 8})[0] == 200


def test_the_library_filters_by_kind_and_a_sheet_leads_back_to_its_frame_set(workbench, tmp_path):
    built_and_saved(workbench)

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=gallery")
        page.click(".library-tab")
        page.wait_for("document.querySelectorAll('.lib-kinds .fchip').length === 4", what="the kind chips")
        chips = page.eval("[...document.querySelectorAll('.lib-kinds .fchip')].map(c => c.innerText.split(String.fromCharCode(10)).join(' ').trim())")
        assert chips == ["all 2", "stills 0", "sheets 1", "animations 1"]

        page.click(".lib-kinds .fchip", 2)  # sheets
        page.wait_for("document.querySelectorAll('.gallery-grid .gallery-tile').length === 1", what="one sheet")
        assert page.eval("document.querySelector('.kind-badge').innerText") == "sheet"

        page.click(".gallery-grid .gallery-tile .thumb")
        page.wait_for("!!document.querySelector('.lib-drawer')", what="the lineage drawer")
        drawer = page.eval("document.querySelector('.lib-drawer').innerText")
        for step in ("Rendered", "Frame set", "Packed"):
            assert step in drawer, step
        assert "deer-walk" in drawer

        page.click(".lib-drawer-actions .btn.filled")
        page.wait_for("!!document.querySelector('.build-scope .stage-title')", what="the pick page")
        assert page.eval("document.querySelector('.setbar-select').value") == "deer-walk"
        assert page.console == []


def test_the_activity_rail_lists_the_build_saves_in_blue_and_filters_them(workbench, tmp_path):
    built_and_saved(workbench)

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=pack")
        page.wait_for("document.querySelectorAll('.rl-label').length >= 3", what="activity rows")
        labels = page.eval("[...document.querySelectorAll('.rl-label')].map(l => l.innerText)")
        assert any(label.startswith("animated") for label in labels)
        assert any(label.startswith("packed") for label in labels)
        assert any(label.startswith("built a set of 3") for label in labels)
        assert page.eval("document.querySelectorAll('.rl-node.build').length") >= 3

        page.click(".rl-filter .rl-count", 3)  # build
        page.wait_for("document.querySelectorAll('.rl-label').length === 3", what="only build rows")
        assert all(
            label.split()[0] in ("built", "packed", "animated")
            for label in page.eval("[...document.querySelectorAll('.rl-label')].map(l => l.innerText)")
        )
        assert page.console == []


def test_the_stepper_spans_above_the_stage_and_the_rail_and_the_rail_has_its_own_toggle(workbench, tmp_path):
    built_and_saved(workbench)

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=pack")
        page.wait_for("!!document.querySelector('.rail .rail-head')", what="the rail")
        box = lambda sel: page.eval(
            f"(() => {{ const r = document.querySelector('{sel}').getBoundingClientRect();"
            " return [r.left, r.top, r.right, r.bottom, document.querySelector('.stepper').scrollWidth,"
            " document.querySelector('.stepper').clientWidth]; })()"
        )
        stepper, rail, stage = box(".stepper"), box(".rail"), box(".work-main")

        # One band across the window, with the stage and the rail starting directly under it.
        assert stepper[0] == 0 and stepper[2] == page.eval("document.documentElement.clientWidth")
        assert rail[1] == stepper[3] == stage[1]
        assert stepper[4] <= stepper[5], "the steps fit without scrolling sideways"
        # The clock is not in the title bar on a wide window; the rail's own handle is the toggle.
        assert page.eval("getComputedStyle(document.querySelector('.clock-narrow')).display") == "none"

        page.click(".rail-chev")
        page.wait_for("!!document.querySelector('.rail.collapsed .rail-handle')", what="the collapsed handle")
        page.wait_for("document.querySelector('.rail').getBoundingClientRect().width === 56", what="the 56px strip")
        page.click(".rail-handle")
        page.wait_for("!document.querySelector('.rail.collapsed')", what="the rail reopening")
        assert page.console == []


def click_text(page, selector: str, text: str) -> None:
    page.eval(
        f"[...document.querySelectorAll({selector!r})].find(b => b.innerText.trim() === {text!r}).click()"
    )


def test_a_refused_overwrite_asks_and_replace_sends_the_same_save_again(workbench, tmp_path):
    built_and_saved(workbench)  # a sheet and an animation are already on disk
    sheet = next((workbench.project / "out").rglob("deer-walk.png"))
    before = sheet.stat().st_mtime_ns

    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=pack")
        page.wait_for("!!document.querySelector('.build-scope .stage-title')", what="the pack page")
        page.wait_for(
            "[...document.querySelectorAll('.build-scope button')].some(b => b.innerText.trim() === 'save sheet' && !b.disabled)",
            what="save enabled",
        )

        click_text(page, ".build-scope button", "save sheet")
        page.wait_for("!!document.querySelector('.replace-ask')", what="the question")
        assert "deer-walk.png already exists" in page.text()

        # Keeping the old one closes the question and writes nothing.
        click_text(page, ".replace-ask button", "keep the old one")
        page.wait_for("!document.querySelector('.replace-ask')", what="the question gone")
        assert sheet.stat().st_mtime_ns == before

        # Asking again and replacing sends the same save, allowed to overwrite.
        click_text(page, ".build-scope button", "save sheet")
        page.wait_for("!!document.querySelector('.replace-ask')", what="the question again")
        click_text(page, ".replace-ask button", "replace")
        page.wait_for("!document.querySelector('.replace-ask')", what="answered")
        page.wait_for("document.body.innerText.includes('packed deer-walk')", what="the save to finish")
        assert page.console == []
    assert sheet.stat().st_mtime_ns > before


def test_a_video_imports_from_the_page(workbench, tmp_path):
    from test_build import make_video

    video = make_video(tmp_path / "clip.mp4")
    with Page(tmp_path / "profile") as page:
        page.goto(f"{workbench.base}/?stage=pick")
        page.wait_for("!!document.querySelector('.start-build')", what="the start page")
        page.click(".start-doors .btn", 1)  # from a video
        page.wait_for("!!document.querySelector('.dialog.wide')", what="the import sheet")
        path = ".dialog.wide input[aria-label='path']"
        page.type_into(path, str(tmp_path))
        page.eval(f"document.querySelector(\"{path}\").dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', bubbles: true}}))")
        page.wait_for("[...document.querySelectorAll('.import-list button')].some(b => b.innerText.includes('clip.mp4'))", what="the video listed")
        click_text(page, ".import-list button", "clip.mp4")
        page.wait_for("document.querySelector(\".dialog.wide input[aria-label='frame set name']\").value === 'clip'", what="the name")
        page.click(".dialog-footer .btn.filled")
        page.wait_for("!!document.querySelector('.build-scope .stage-title')", what="the pick page")
        assert page.eval("document.querySelector('.setbar-select').value") == "clip"
        assert page.console == []
