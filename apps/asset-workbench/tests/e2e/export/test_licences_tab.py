"""game › licences (shared/licences_tab.tsx, canvas 2026-11-21 C2): the files the game export
wrote, the ones to look at first, the clear ones in a line, and the credits and disclosure."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from export.test_game_licences import H3, QWEN_2_1, _exported, _made_with
from export.test_sound_export import _used_door
from playwright.sync_api import expect
from stand_in_voice import speaking

from e2e.conftest import open_stage


def _open_tab(page, workbench, body):
    post_json(workbench.base, "/preferences", {"values": {"export.game": body}, "scope": "global"})
    open_stage(page, workbench, "prompts")
    page.goto(f"{workbench.base}/#/game?tab=licences")


def test_the_tab_opens_on_the_files_to_look_at_and_folds_the_clear_ones(workbench, tmp_path, page):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "idle-set", "r1", QWEN_2_1)
    post_json(workbench.base, "/settings", {"studio_region": "elsewhere"})
    _made_with(workbench.project, "attack-set", "c1", H3, media="video")

    _open_tab(page, workbench, body)

    expect(page.get_by_role("tab", name="licences")).to_have_attribute("aria-selected", "true")
    expect(page.get_by_role("note")).to_contain_text("1 file in the game's folder")
    table = page.get_by_role("table", name="files in the game's folder")
    expect(table.get_by_role("row")).to_have_count(2)  # its head and the one file
    expect(table).to_contain_text("moss_imp/idle.png")
    expect(table).to_contain_text("not for games you sell")
    expect(page.get_by_text("1 more file is clear")).to_be_visible()
    expect(page.get_by_text("read for a studio outside the EU")).to_be_visible()

    page.get_by_role("button", name="every file").click()
    expect(table.get_by_role("row")).to_have_count(3)
    expect(table).to_contain_text("with a condition")
    # its own set, not every set of the game
    idle = table.get_by_role("row").filter(has_text="moss_imp/idle.png")
    expect(idle.get_by_role("link")).to_have_attribute("href", re.compile(r"[?&]set=idle-set(&|$)"))
    expect(page.get_by_role("button", name="copy disclosure")).to_be_visible()
    expect(page.locator(".card")).to_contain_text("MiniMax H3")


def test_a_sound_is_traced_to_its_track_and_the_voice_servers_model(
    workbench, tmp_path, page, monkeypatch
):
    speaking(monkeypatch)
    _used_door(workbench)
    # A take is a row of its own; the track it became in the assets has another id.
    (take,) = get_json(workbench.base, "/sound-effects.json")["sounds"][0]["takes"]
    track = take["library_id"]
    game = tmp_path / "heard-game"
    game.mkdir()
    body = {"engine": "godot", "folder": str(game), "sounds": True}
    post_json(workbench.base, "/catalog/export/game", body)

    _open_tab(page, workbench, body)

    table = page.get_by_role("table", name="files in the game's folder")
    door = table.get_by_role("row").filter(has_text="sounds/game/door_creak_1.wav")
    expect(door).to_contain_text("smidja-voice")
    expect(door).to_contain_text("commercial ok")
    link = door.get_by_role("link", name="show its track →")
    expect(link).to_have_attribute("href", re.compile(rf"[?&]item={track}(&|$)"))


def test_with_nothing_exported_the_tab_says_so(workbench, page):
    open_stage(page, workbench, "prompts")
    page.goto(f"{workbench.base}/#/game?tab=licences")

    expect(page.get_by_text("nothing exported to the game yet")).to_be_visible()


def test_the_models_view_has_a_row_per_model_with_its_links(workbench, tmp_path, page):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "attack-set", "c1", H3, media="video")

    _open_tab(page, workbench, body)
    page.get_by_role("button", name="the models").click()

    table = page.get_by_role("table", name="models the game's files came from")
    expect(table.get_by_role("row")).to_have_count(2)  # its head and MiniMax H3
    expect(table).to_contain_text("video_minimax_h3_image_to_video")
    expect(table).to_contain_text("not in the EU")
    link = table.get_by_role("link", name="MiniMax H3's licence")
    expect(link).to_have_attribute(
        "href", "https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE"
    )


def test_settings_models_opens_on_the_supported_ones_and_shows_every_known_one(workbench, page):
    open_stage(page, workbench, "prompts")
    page.goto(f"{workbench.base}/#/settings/models")

    table = page.get_by_role("table", name="models")
    expect(table.get_by_role("row")).to_have_count(7)  # its head and the six starters' models
    expect(page.get_by_role("note")).to_contain_text("2 of the supported models are restricted")
    expect(table.get_by_role("link", name="Qwen3-VL's page")).to_have_attribute(
        "href", "https://github.com/QwenLM/Qwen3-VL"
    )
    expect(table.get_by_role("row").filter(has_text="Qwen3-VL")).to_contain_text("commercial ok")

    expect(page.get_by_role("link", name="ComfyUI workflow templates")).to_have_attribute(
        "href", "https://github.com/Comfy-Org/workflow_templates"
    )

    page.get_by_role("button", name="every known model").click()
    krea = table.get_by_role("row").filter(has_text="Krea 2")
    expect(krea).to_contain_text("with a condition")
    expect(krea).to_contain_text("works, not tested")
