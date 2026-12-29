"""Export game assets: the coverage tab's export menu opens a dialog that plans the sheets, holds back
the one whose height drifts, and writes the ticked ones into the game's folder."""

from __future__ import annotations

import json
import re

from conftest import features_on, get_json, make_character, post_json, until
from export.test_sound_export import _used_door
from PIL import Image
from playwright.sync_api import expect
from stand_in_voice import speaking

from e2e.catalog.test_catalog_page import enemy, open_catalog
from e2e.conftest import import_set
from e2e.frames.test_character_size import walker


def steady(n: int) -> Image.Image:
    """A figure 64 px tall standing on row 90 of a transparent 96x96 cell."""
    image = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    for y in range(26, 90):
        for x in range(40, 56):
            image.putpixel((x, y), (200 - n, 80, 40, 255))
    return image


def link(workbench, character, kind, ref, status="approved", *, loops=False):
    """The slot made from set ``ref``; ``loops`` makes its type one that loops, so its height is
    held to the character's."""
    if loops:
        post_json(workbench.base, "/catalog/anim-types/save", {"id": kind, "loops": True})
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": kind,
            "status": status,
            "source": {"kind": "frameset", "ref": ref, "project": str(workbench.project)},
        },
    )


def manifest_tab(dialog):
    """The assets.json the export keeps: the second tab of the left pane (D11)."""
    dialog.get_by_role("tab", name="assets.json").click()
    return dialog.get_by_label("assets.json", exact=True)


def rows_tab(dialog):
    """What will be written: the first tab, a row per sheet."""
    dialog.get_by_role("tab", name=re.compile("^sheets")).click()
    return dialog.locator(".game-table tbody tr")


def test_the_export_menu_plans_the_sheets_holds_back_the_drifting_one_and_writes_the_rest(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, steady, count=4, name="idle-set")
    import_set(workbench, tmp_path, walker, count=6, name="attack-set")
    character, kinds = enemy(workbench, directions=1)
    post_json(workbench.base, "/catalog/characters/save", {"id": character, "standing_height": 64})
    link(workbench, character, kinds["idle"], "idle-set")
    link(workbench, character, kinds["attack"], "attack-set", loops=True)
    game = tmp_path / "knight-quest"
    game.mkdir()

    open_catalog(workbench, page, "coverage")
    page.get_by_role("button", name="export").click()
    page.get_by_role("menuitem", name=re.compile("^game assets")).click()
    dialog = page.get_by_role("dialog", name="export game assets")
    # The engine is a chip each, the chosen one's hint saying what it writes (desktop look, G).
    engines = dialog.get_by_role("radiogroup", name="engine")
    expect(engines.get_by_role("radio", name="Godot")).to_have_attribute("aria-checked", "true")
    expect(engines.get_by_role("radio", name="plain")).to_be_visible()
    expect(dialog.get_by_text("each sheet as a SpriteFrames resource")).to_be_visible()
    # D11: what will be written is the list on the left, "which" its filter; the tab counts the rows.
    expect(dialog.get_by_text("1 ready · 1 held back")).to_have_count(1)
    expect(dialog.get_by_role("tab", name=re.compile("^sheets"))).to_contain_text("2")
    rows = dialog.locator(".game-table tbody tr")
    expect(rows).to_have_count(2)
    expect(rows.nth(0)).to_contain_text("moss_imp/attack")
    expect(rows.nth(0).locator(".badge")).to_have_text(re.compile(r"^height off \d+%$"))
    expect(rows.nth(0).get_by_label("export moss_imp/attack")).not_to_be_checked()
    expect(rows.nth(1)).to_contain_text("moss_imp/idle")
    expect(rows.nth(1).locator(".badge")).to_have_text("approved")
    expect(dialog.get_by_text("moss_imp/attack is held back")).to_be_visible()
    expect(manifest_tab(dialog)).to_contain_text('"idle"')
    expect(dialog.get_by_label("assets.json", exact=True)).not_to_contain_text('"attack"')
    rows = rows_tab(dialog)

    go = dialog.get_by_role("button", name=re.compile(r"^export \d+ sheets?$"))
    expect(go).to_be_disabled()  # no folder yet
    dialog.get_by_title("type or paste a path").fill(str(game))
    expect(go).to_have_text("export 1 sheet")
    expect(rows.nth(1).locator(".game-in")).to_have_text("new")  # the plan knows the game's folder

    # Ticking the held row writes it anyway, and the manifest follows the ticks.
    rows.nth(0).get_by_label("export moss_imp/attack").check()
    expect(go).to_have_text("export 2 sheets")
    expect(manifest_tab(dialog)).to_contain_text('"attack"')
    rows = rows_tab(dialog)
    rows.nth(0).get_by_label("export moss_imp/attack").uncheck()
    expect(go).to_have_text("export 1 sheet")

    with page.expect_response("**/catalog/export/game") as answer:
        go.click()
    assert answer.value.status == 200, answer.value.text()
    expect(dialog).to_have_count(0)
    expect(page.locator(".toast", has_text="wrote 1 sheet and assets.json")).to_be_visible()
    assert sorted(p.name for p in (game / "moss_imp").iterdir()) == [
        "idle.json",
        "idle.png",
        "idle.tres",
    ]
    manifest = json.loads((game / "assets.json").read_text(encoding="utf-8"))
    assert manifest["moss_imp"]["idle"]["default"]["sheet"] == "moss_imp/idle.png"
    assert manifest["moss_imp"]["idle"]["default"]["frames"] == 4
    assert (game / "moss_imp" / "idle.png").stat().st_size > 0


def test_a_sheet_changed_in_the_game_says_so_and_is_kept_unless_replace_is_chosen(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, steady, count=4, name="idle-set")
    character, kinds = enemy(workbench, directions=1)
    post_json(workbench.base, "/catalog/characters/save", {"id": character, "standing_height": 64})
    link(workbench, character, kinds["idle"], "idle-set")
    game = tmp_path / "knight-quest"
    game.mkdir()
    post_json(workbench.base, "/catalog/export/game", {"folder": str(game)})
    tres = game / "moss_imp" / "idle.tres"
    tres.write_text(tres.read_text(encoding="utf-8") + "\n; tuned in Godot\n", encoding="utf-8")

    open_catalog(workbench, page, "coverage")
    page.get_by_role("button", name="export").click()
    page.get_by_role("menuitem", name=re.compile("^game assets")).click()
    dialog = page.get_by_role("dialog", name="export game assets")
    dialog.get_by_title("type or paste a path").fill(str(game))

    row = dialog.locator(".game-table tbody tr").first
    expect(row.locator(".badge")).to_have_text("changed in game")
    expect(row.locator(".game-in")).to_have_text("changed")
    expect(
        dialog.get_by_text("1 file in the game's folder changed since the workbench wrote it")
    ).to_be_visible()
    expect(
        dialog.get_by_text(re.compile(r"0 new · 2 to update · 1 changed in the game"))
    ).to_be_visible()
    choice = dialog.get_by_role("group", name="files changed since the workbench wrote them")
    expect(choice.get_by_role("button", name="keep the game's")).to_have_attribute(
        "aria-pressed", "true"
    )

    with page.expect_response("**/catalog/export/game") as answer:
        dialog.get_by_role("button", name="export 1 sheet").click()
    assert answer.value.json()["skipped"] == [
        {"id": "moss_imp/idle", "why": "kept the game's copy"}
    ]
    assert "tuned in Godot" in tres.read_text(encoding="utf-8")

    page.get_by_role("button", name="export").click()
    page.get_by_role("menuitem", name=re.compile("^game assets")).click()
    dialog.get_by_role("group", name="files changed since the workbench wrote them").get_by_role(
        "button", name="replace"
    ).click()
    with page.expect_response("**/catalog/export/game") as answer:
        dialog.get_by_role("button", name="export 1 sheet").click()
    assert answer.value.json()["written"] == [
        {"id": "moss_imp/idle", "files": ["moss_imp/idle.tres"]}
    ]
    assert "tuned in Godot" not in tres.read_text(encoding="utf-8")


def test_an_empty_plan_names_its_cause_by_which_sheets_were_asked_for(workbench, page, tmp_path):
    """Flow review S6: a slot that has its frame set and was never approved is the usual cause,
    and the dialog said to link a frame set."""
    import_set(workbench, tmp_path, steady, count=4, name="idle-set")
    character, kinds = enemy(workbench, directions=1)
    link(workbench, character, kinds["idle"], "idle-set", status="in_progress")

    open_catalog(workbench, page, "coverage")
    page.get_by_role("button", name="export").click()
    page.get_by_role("menuitem", name=re.compile("^game assets")).click()
    dialog = page.get_by_role("dialog", name="export game assets")

    # The empty state stands where the list would, right under the filter it says to change.
    expect(
        dialog.locator(".game-list-empty").get_by_text(
            "No animation made from a frame set is approved yet."
        )
    ).to_be_visible()
    which = dialog.get_by_role("group", name="which sheets")
    # Each choice says how many sheets it would list.
    expect(which.get_by_role("button")).to_have_text(["approved 0", "+ to review 0", "all 1"])
    which.get_by_role("button", name=re.compile(r"^\+ to review")).click()
    expect(dialog.get_by_text("is approved or to review.")).to_be_visible()
    which.get_by_role("button", name=re.compile(r"^all \d")).click()
    expect(dialog.locator(".game-table tbody tr")).to_have_count(1)


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


def _greeted(wb) -> str:
    """Fox's line *greet*, recorded once and not picked yet; its take."""
    fox = make_character(wb.base, "Fox")["id"]
    _ok(wb, "/voices/choose", {"character_id": fox, "speaker": "ryan"})
    said = {"character_id": fox, "name": "greet", "words": "Who goes there?"}
    (line,) = _ok(wb, "/voices/lines", {"lines": [said]})["lines"]
    job = _ok(wb, "/voices/record", {"lines": [line], "takes": 1})["render"]["id"]

    def recorded() -> list[str] | None:
        ended = next(e for e in get_json(wb.base, "/renders")["entries"] if e["id"] == job)
        return ended["result"]["takes"] if ended["state"] == "done" else None

    return until(recorded)[0]


def _reword(wb, words: str) -> None:
    (line,) = get_json(wb.base, "/voices.json")["lines"]
    _ok(wb, "/voices/lines", {"lines": [{"id": line["id"], "words": words}]})


def test_the_sounds_and_lines_go_along_from_the_sound_place(workbench, page, tmp_path, monkeypatch):
    speaking(monkeypatch)
    features_on(workbench.base, "voices", "sound-effects")
    _used_door(workbench)
    take = _greeted(workbench)
    game = tmp_path / "knight-quest"
    game.mkdir()

    page.goto(f"{workbench.base}/#/sound?side=effects")
    page.get_by_role("button", name="export…").click()
    dialog = page.get_by_role("dialog", name="export game assets")
    heard = dialog.get_by_role("tab", name=re.compile("^sounds and lines"))
    expect(heard).to_have_attribute("aria-selected", "true")
    expect(heard).to_contain_text("1")
    table = dialog.get_by_role("table", name="sounds and lines to export")
    expect(table).to_contain_text("outside a character")
    expect(table).to_contain_text("door_creak.tres · 1 take")
    # The line has a take and none picked: counted, with the way to where it is picked.
    expect(dialog.get_by_text("1 with takes and none picked")).to_be_visible()
    dialog.get_by_role("link", name="pick in sound").click()
    expect(dialog).to_have_count(0)
    expect(page).to_have_url(re.compile("side=voices"))

    _ok(workbench, "/voices/mark", {"pick": [take]})
    _reword(workbench, "Halt.")
    page.get_by_role("button", name="export…").click()
    dialog.get_by_title("type or paste a path").fill(str(game))
    row = (
        table.locator("tr")
        .filter(has_text="Halt.")
        .or_(table.locator("tr").filter(has_text="Who goes there?"))
    )
    expect(row.locator(".badge")).to_have_text("its words changed")
    expect(row.get_by_role("checkbox")).not_to_be_checked()
    expect(dialog.get_by_text("its words changed since it was recorded")).to_be_visible()
    table.get_by_role("button", name="fold outside a character").click()
    expect(table.get_by_text("door_creak.tres")).to_have_count(0)
    expect(dialog.get_by_role("button", name="export 1 sound")).to_be_enabled()
    row.get_by_role("checkbox").check()
    with page.expect_response("**/catalog/export/game") as answer:
        dialog.get_by_role("button", name="export 2 sounds").click()
    assert answer.value.status == 200, answer.value.text()
    expect(page.locator(".toast", has_text="wrote 2 sounds and sounds.json")).to_be_visible()
    assert (game / "sounds" / "game" / "door_creak.tres").is_file()
    assert (game / "voices" / "lines" / "fox" / "greet_1.wav").is_file()


def test_sounds_unticked_stay_unticked_and_take_their_tabs_along(
    workbench, page, tmp_path, monkeypatch
):
    speaking(monkeypatch)
    features_on(workbench.base, "voices", "sound-effects")
    _used_door(workbench)
    game = tmp_path / "knight-quest"
    game.mkdir()

    page.goto(f"{workbench.base}/#/sound?side=effects")
    page.get_by_role("button", name="export…").click()
    dialog = page.get_by_role("dialog", name="export game assets")
    # They go unless the game said no.
    expect(dialog.get_by_role("tab", name=re.compile("^sounds and lines"))).to_contain_text("1")
    choice = dialog.get_by_label("sounds and lines, with sounds.json")
    expect(choice).to_be_checked()
    choice.uncheck()
    expect(dialog.get_by_role("tab")).to_have_text([re.compile("^sheets"), "assets.json"])
    dialog.get_by_role("button", name="cancel").click()
    page.get_by_role("button", name="export…").click()
    expect(choice).not_to_be_checked()
    expect(dialog.get_by_role("tab", name=re.compile("^sounds"))).to_have_count(0)
