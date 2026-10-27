"""An item's history on the page: the viewer and the library drawer show what it was made
from and what was made from it, and every step opens where that item lives."""

from __future__ import annotations

import json
import re

import pytest
from conftest import WORKFLOW, FakeComfyClient, MediaComfyClient, post_json
from playwright.sync_api import expect

from e2e.conftest import seed_prompts


@pytest.fixture
def chain(workbench, tmp_path):
    """A still, clips rendered with it as their start frame, the still kept, frames from a clip, a sheet."""
    base = workbench.base
    post_json(base, "/prompts/generate", {"anchor": "a fox girl", "count": 3})
    post_json(base, "/prompts/save", {})
    _, made = post_json(base, "/generate/queue", {"workflow": "flux.json"})
    still = made["images"][0]["id"]
    graph = json.loads(json.dumps(WORKFLOW))
    del graph["9"]
    graph["12"] = {
        "class_type": "VHS_VideoCombine",
        "inputs": {"images": ["8", 0], "frame_rate": 16},
    }
    graph["10"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "start.png"},
        "_meta": {"title": "start frame"},
    }
    (tmp_path / "wan-i2v.json").write_text(json.dumps(graph), encoding="utf-8")
    _, imported = post_json(
        base, "/generate/import", {"path": str(tmp_path / "wan-i2v.json"), "scope": "project"}
    )
    workbench.fakes.comfy = MediaComfyClient
    _, rendered = post_json(
        base, "/generate/queue", {"workflow": imported["imported"]["ref"], "sources": {"10": still}}
    )
    workbench.fakes.comfy = FakeComfyClient
    clip = rendered["images"][-1]["id"]
    post_json(base, "/gallery/keep-all", {"ids": [still]})
    post_json(base, "/gallery/save", {})
    post_json(
        base,
        "/build/frames/import",
        {"source": "video", "render_id": clip, "name": "fox-turn", "max_frames": 2},
    )
    assert post_json(base, "/build/pack/save", {"mode": "grid", "columns": 2})[0] == 200
    return {"base": base, "still": still, "clip": clip}


def test_the_viewer_and_the_library_drawer_lead_a_clip_and_a_sheet_back_to_the_still(chain, page):
    # The viewer shows a clip's start frame, and opening it goes to the still.
    page.goto(f"{chain['base']}/#/projects/workflow/gallery?image={chain['clip']}")
    viewer = page.get_by_role("dialog", name="image details")
    viewer.get_by_role("tab", name="history").click()
    history = viewer.get_by_role("region", name="history")
    expect(history.locator(".hist-role").first).to_have_text("start frame")
    expect(history.locator(".hist-card").first).to_contain_text("still")
    expect(history.locator(".hist-made")).to_contain_text("frame set")

    history.locator(".hist-card-main").first.click()
    expect(page).to_have_url(re.compile(f"image={chain['still']}"))
    expect(viewer.locator(".lbx-title")).to_contain_text("image")
    made = viewer.get_by_role("region", name="history").locator(".hist-tile")
    expect(made.first).to_be_visible()
    assert made.count() >= 2  # the clips, and the library entry it was kept as

    # The library's drawer leads a sheet back through its frame set to the still.
    page.goto(f"{chain['base']}/#/library?kind=sheet")
    page.locator(".gallery-grid .gallery-tile").first.locator(".thumb img").click()
    drawer = page.get_by_role("dialog", name="where this came from")
    roles = drawer.locator(".hist-role")
    expect(roles).to_have_count(4)
    expect(roles.nth(0)).to_contain_text("packed from")
    expect(roles.nth(1)).to_have_text("2 frames of")
    expect(roles.nth(2)).to_have_text("start frame")
    expect(roles.nth(3)).to_have_text("from the prompt")
    expect(drawer.locator(".hist-prompt")).to_have_text(re.compile("a sprite variation"))

    drawer.locator(".hist-card-main").first.click()  # the frame set: build opens on it
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "fox-turn"
    )


def test_a_kept_still_in_the_library_leads_to_its_render_in_the_gallery(chain, page):
    page.goto(f"{chain['base']}/#/library?kind=still")
    page.locator(".gallery-grid .gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator(".lbx-params")).to_contain_text("flux.json")  # the settings came with it
    viewer.get_by_role("tab", name="history").click()
    history = viewer.get_by_role("region", name="history")
    expect(history.locator(".hist-role").first).to_have_text("kept from")

    history.locator(".hist-card-main").first.click()
    expect(page).to_have_url(re.compile(f"/gallery\\?.*image={chain['still']}"))
    viewer = page.get_by_role("dialog", name="image details")
    viewer.get_by_role("tab", name="history").click()
    expect(viewer.get_by_role("region", name="history")).to_be_visible()


def test_a_render_made_from_nothing_says_so(workbench, page):
    seed_prompts(workbench, 3)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    page.goto(f"{workbench.base}/#/projects/workflow/gallery?image={made['images'][0]['id']}")
    viewer = page.get_by_role("dialog", name="image details")
    viewer.get_by_role("tab", name="history").click()
    history = viewer.get_by_role("region", name="history")
    expect(history.locator(".hist-empty")).to_contain_text("nothing has been made from it yet")
