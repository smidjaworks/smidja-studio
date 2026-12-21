"""Edit's properties panel: docks of tabs (ui/panel_tabs.tsx), each dock showing its one tab, the tabs
moved by their menu or by a drag, folded, remembered; a dot on a tab holding something live; the
scope row at the head of a tab that acts on frames."""

from __future__ import annotations

import re

from conftest import SIZE, choose, chosen, method_tile, open_section
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

# A window tall enough for two docks at once; the suite's own (860 high) opens one at a time.
TALL = {"width": 1440, "height": 1080}


def sprite_set(workbench, tmp_path, count=2):
    """A sprite on white, the way a generator paints one: enough for every tab to fill."""

    def sprite(n):
        image = Image.new("RGBA", (96, 96), (255, 255, 255, 255))
        for y in range(20, 80):
            for x in range(28, 68):
                image.putpixel((x, y), (40 + n * 20, 90, 160, 255))
        return image

    import_set(workbench, tmp_path, sprite, count=count, name="imp", prefix="idle")


def docks(panel) -> list[list[str]]:
    """The tabs of each dock, top to bottom, as the strips hold them (» ones left out)."""
    return panel.evaluate(
        "el => [...el.querySelectorAll('.ptabs-dock')].map(d => [...d.querySelectorAll('[role=tab]')].map(t => t.dataset.tab))"
    )


def tab(panel, name):
    return panel.get_by_role("tab", name=name, exact=True)


def test_two_docks_show_a_tab_each_and_a_tab_says_what_it_is_set_to(workbench, page, tmp_path):
    page.set_viewport_size(TALL)
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    expect(method_tile(panel, "smooth")).to_have_attribute("aria-pressed", "true")
    assert docks(panel) == [
        ["background", "strays", "selection", "colours"],
        ["size", "anchors", "history", "versions"],
    ]
    # Background and size are both on screen: nothing closes when another opens.
    expect(tab(panel, "background")).to_have_attribute("aria-selected", "true")
    expect(tab(panel, "size")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".size-section")).to_be_visible()
    # Each tab says what it is set to on hover, as a folded section's head did.
    expect(tab(panel, "selection")).to_have_attribute("title", "none · band 1px")
    expect(tab(panel, "size")).to_have_attribute("title", "source size")
    # No frame of the set has anchors, so none is missing them: no amber dot.
    expect(tab(panel, "anchors")).to_have_attribute("title", "none yet")
    expect(tab(panel, "anchors").locator(".ptabs-dot")).to_have_count(0)

    with page.expect_response("**/build/edit/resize"):
        panel.locator(".size-section .pills button", has_text="custom").click()
    expect(tab(panel, "size")).to_have_attribute("title", "64×64 · pad · centre")
    # The anchor grid offers what resize knows: the centre and the feet.
    grid = panel.get_by_role("group", name="anchor")
    expect(grid.locator("button:not([disabled])")).to_have_count(2)
    with page.expect_response("**/build/edit/resize"):
        grid.get_by_role("button", name="feet").click()
    expect(tab(panel, "size")).to_have_attribute("title", "64×64 · pad · feet")
    # Another tab of the same dock takes the dock; background stays.
    open_section(panel, "history")
    expect(panel.locator(".size-section")).to_have_count(0)
    expect(panel.locator(".history-item")).to_have_count(1)
    expect(panel.get_by_role("group", name="method")).to_be_visible()
    # The save foot is under every dock.
    expect(panel.get_by_role("button", name=re.compile(r"^save v\d"))).to_be_visible()


def test_a_tab_moves_by_its_menu_and_by_a_drag_and_the_layout_is_remembered(
    workbench, page, tmp_path
):
    page.set_viewport_size(TALL)
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    tab(panel, "history").wait_for()

    # Right-click: up into the first dock, where it is the tab shown.
    tab(panel, "history").click(button="right")
    page.get_by_role("menuitem", name="move to the dock above").click()
    # Five tabs are more than the strip holds: the one shown stays on it, two wait behind ».
    assert docks(panel) == [["background", "strays", "history"], ["size", "anchors", "versions"]]
    tab(panel, "strays").click(button="right")
    page.get_by_role("menuitem", name="move to the dock below").click()
    assert docks(panel) == [
        ["background", "selection", "colours", "history"],
        ["size", "anchors", "versions", "strays"],
    ]
    expect(tab(panel, "history")).to_have_attribute("aria-selected", "true")

    # The keyboard: shift+F10 on a focused tab opens the same menu; a new dock under its own.
    tab(panel, "versions").focus()
    page.keyboard.press("Shift+F10")
    # The lit row is the menu's active descendant; Esc gives the focus back to the tab.
    menu = page.get_by_role("menu")
    expect(menu).to_have_attribute("aria-activedescendant", re.compile(r"^ctx-menu-\d+-\d+$"))
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)
    expect(tab(panel, "versions")).to_be_focused()
    page.keyboard.press("Shift+F10")
    page.get_by_role("menuitem", name="move to a new dock").click()
    assert docks(panel) == [
        ["background", "selection", "colours", "history"],
        ["size", "anchors", "strays"],
        ["versions"],
    ]

    # A drag onto another strip puts the tab there; a dock it leaves empty goes.
    tab(panel, "versions").drag_to(tab(panel, "size"))
    assert docks(panel) == [
        ["background", "selection", "colours", "history"],
        ["versions", "size", "anchors", "strays"],
    ]
    # A drag onto the bar between two docks makes a dock there.
    tab(panel, "selection").drag_to(panel.locator('.ptabs-gap[data-gap="1"]'))
    assert docks(panel) == [
        ["background", "colours", "history"],
        ["selection"],
        ["versions", "size", "anchors", "strays"],
    ]

    with page.expect_request("**/preferences"):
        tab(panel, "anchors").click()
    page.reload()
    panel = page.locator(".edit-panel")
    tab(panel, "anchors").wait_for()
    assert docks(panel) == [
        ["background", "colours", "history"],
        ["selection"],
        ["versions", "size", "anchors", "strays"],
    ]
    expect(tab(panel, "anchors")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".anchors-section")).to_be_visible()


def test_docks_and_the_panel_fold_and_tabs_that_do_not_fit_wait_behind_more(
    workbench, page, tmp_path
):
    page.set_viewport_size(TALL)
    sprite_set(workbench, tmp_path, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    tab(panel, "size").wait_for()

    # The second dock folds to its strip; the first takes the height.
    panel.get_by_role("button", name="fold this dock").nth(1).click()
    expect(panel.locator(".size-section")).to_have_count(0)
    expect(panel.locator(".ptabs-dock.folded")).to_have_count(1)
    # A click on a tab of a folded dock opens it again.
    tab(panel, "anchors").click()
    expect(panel.locator(".anchors-section")).to_be_visible()

    # The whole panel folds to a column of icons, the save button under it; an icon opens it on that tab.
    panel.get_by_role("button", name="fold the panel to icons").click()
    expect(panel.locator(".ptabs-icon")).to_have_count(9)
    expect(panel.get_by_role("tab")).to_have_count(0)
    expect(panel.get_by_role("button", name=re.compile(r"^save v\d"))).to_be_visible()
    panel.get_by_role("button", name="selection", exact=True).click()
    expect(tab(panel, "selection")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".selection-section")).to_be_visible()

    # Every tab in one dock: the strip cannot hold eight, the rest wait behind ».
    for name in ("size", "anchors", "history", "versions"):
        tab(panel, name).click(button="right")
        page.get_by_role("menuitem", name="move to the dock above").click()
    expect(panel.locator(".ptabs-dock")).to_have_count(1)
    more = panel.locator(".ptabs-more > button")
    expect(more).to_be_visible()
    shown = len(docks(panel)[0])
    assert 1 < shown < 8
    expect(more).to_have_text(str(8 - shown))  # a chevrons icon, then the count
    # A tab behind » is one pick away, and then on the strip.
    open_section(panel, "history")
    expect(tab(panel, "history")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".history-item")).to_have_count(1)


def test_one_work_on_row_over_the_docks_is_the_batch_the_filmstrip_checks(
    workbench, page, tmp_path
):
    sprite_set(workbench, tmp_path, count=3)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    count = page.locator(".film-count")
    scope = panel.get_by_role("group", name="work on")
    expect(scope).to_have_count(1)
    expect(scope.get_by_role("button", name="this frame")).to_have_attribute("aria-pressed", "true")
    expect(scope.get_by_role("button", name="0 checked")).to_be_disabled()

    scope.get_by_role("button", name="all 3").click()
    expect(count).to_have_text("3 of 3 checked")
    expect(panel.get_by_role("button", name="remove background")).to_contain_text("from 3 frames")
    scope.get_by_role("button", name="this frame").click()
    expect(count).to_have_text("3 frames")

    # Two checked on the strip: the row says so, and gives them back after "this frame".
    page.locator(".film-tile .tile-check").nth(1).click()
    page.locator(".film-tile .tile-check").nth(2).click()
    expect(scope.get_by_role("button", name="2 checked")).to_have_attribute("aria-pressed", "true")
    scope.get_by_role("button", name="this frame").click()
    expect(count).to_have_text("3 frames")
    scope.get_by_role("button", name="2 checked").click()
    expect(count).to_have_text("2 of 3 checked")

    # The same row over every tab; anchors placed land on what it says.
    open_section(panel, "anchors")
    expect(scope).to_have_count(1)
    scope.get_by_role("button", name="all 3").click()
    page.keyboard.press("a")
    page.locator("canvas.pixels").click()
    expect(page.locator(".film-marks .has-anchors")).to_have_count(3)


def test_a_low_window_opens_one_dock_and_a_tall_one_shows_both_again(workbench, page, tmp_path):
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    tab(panel, "size").wait_for()
    expect(panel.locator(".ptabs-dock.folded")).to_have_count(1)
    expect(panel.get_by_role("group", name="method")).to_be_visible()

    # A tab of the folded dock opens it and folds the other.
    tab(panel, "history").click()
    expect(panel.locator(".history-item")).to_have_count(1)
    expect(panel.get_by_role("group", name="method")).to_have_count(0)
    expect(panel.locator(".ptabs-dock.folded")).to_have_count(1)

    page.set_viewport_size(TALL)
    expect(panel.locator(".ptabs-dock.folded")).to_have_count(0)
    expect(panel.get_by_role("group", name="method")).to_be_visible()
    expect(panel.locator(".history-item")).to_have_count(1)


def test_the_page_has_one_filled_button_the_save_which_then_opens_the_sheet(
    workbench, page, tmp_path
):
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    filled = page.locator(".edit-page .btn.filled")
    for name in ("background", "strays", "selection", "size", "anchors", "history", "versions"):
        open_section(panel, name)
        expect(filled).to_have_count(1)
    expect(filled).to_have_text("save v2")

    filled.click()

    expect(page.locator(".toast", has_text="saved v2 · 2 frames")).to_be_visible()
    expect(filled).to_have_text("open the sheet →")
    expect(panel.get_by_role("button", name="more save choices")).to_have_count(0)
    filled.click()
    expect(page).to_have_url(re.compile(r"/sheet"))


def test_the_caret_saves_and_opens_the_sheet_or_makes_a_new_set_of_the_hand_work(
    workbench, page, tmp_path
):
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    caret = page.locator(".panel-foot").get_by_role("button", name="more save choices")
    caret.click()
    page.get_by_role("menuitem", name="save as a new set…").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("textbox")).to_have_value("imp-edit")
    with page.expect_response("**/build/frames/derive") as made:
        dialog.get_by_role("button", name="make the set").click()
    body = made.value.json()
    assert body["name"] == "imp-edit" and body["source"]["kind"] == "edit"
    expect(page.locator(".setbar-from")).to_have_text("↩ from imp")

    caret.click()
    page.get_by_role("menuitem", name="save v2 and open the sheet →").click()
    expect(page).to_have_url(re.compile(r"/sheet"))


def test_the_seldom_touched_knobs_wait_behind_more_and_the_size_chip_shows_with_its_tab(
    workbench, page, tmp_path
):
    page.set_viewport_size(TALL)
    sprite_set(workbench, tmp_path, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    more = panel.get_by_role("button", name="more · sample depth, everywhere")
    expect(panel.get_by_text("sample depth", exact=True)).to_have_count(0)
    # despill is a switch beside the smooth knobs, not behind more.
    expect(panel.get_by_text("despill faded edges")).to_be_visible()
    more.click()
    expect(panel.get_by_text("sample depth", exact=True)).to_be_visible()
    # outline reads neither: its "more" holds only the pixel grid.
    method_tile(panel, "outline").click()
    expect(panel.locator(".fold-more")).to_have_text("less")
    panel.locator(".fold-more").click()
    expect(panel.locator(".fold-more")).to_have_text("more · pixel grid")
    panel.locator(".fold-more").click()
    method_tile(panel, "smooth").click()
    panel.get_by_role("button", name="less").click()
    expect(panel.get_by_text("sample depth", exact=True)).to_have_count(0)

    with page.expect_response("**/build/edit/resize"):
        panel.locator(".size-section .pills button", has_text="side").click()
    with page.expect_response("**/build/edit/resize"):
        choose(panel.locator(".size-section"), SIZE, "32")
    chip = page.locator(".hud-chip.saved-size")
    expect(chip).to_have_text("preview 32×32")
    # A save would not resize, so away from the tab the canvas says nothing of a size.
    open_section(panel, "history")
    expect(panel.get_by_label(SIZE)).to_have_count(0)
    expect(chip).to_have_count(0)
    open_section(panel, "size")
    chip.click()
    expect(chosen(panel, SIZE)).to_have_attribute("data-value", "32")
    # The chip sits on the canvas; clicking it must not have painted a stroke.
    open_section(panel, "history")
    expect(panel.locator(".history-item")).to_have_count(1)


def test_the_dock_arithmetic_puts_a_saved_layout_right_and_moves_tabs(workbench, page, tmp_path):
    """ui/panel_tabs.tsx's pure functions, in the page: a stale layout is mended, a move lands where asked."""
    sprite_set(workbench, tmp_path, count=1)
    open_stage(page, workbench, "edit")
    page.locator(".edit-panel .ptabs-strip").first.wait_for()
    out = page.evaluate(
        """async () => {
          const p = await import('/ui/panel_tabs.js');
          const ids = ['a', 'b', 'c', 'd'];
          const fallback = { docks: [{ tabs: ['a', 'b'], active: 'a' }, { tabs: ['c', 'd'], active: 'c' }] };
          const one = (l) => l.docks.map((d) => d.tabs.join('') + ':' + d.active);
          const start = () => p.conformDocks(null, ids, fallback);
          const l = await import('/ui/panel_tabs_layout.js');
          const solo = l.showTab(start(), 'b', true);
          const low = (layout) => l.laidOut(layout, true).docks.map((d) => (d.folded ? '-' : '+') + d.active);
          return {
            low: [low(start()), low(p.showTab(start(), 'd')), low(l.foldedDock(start(), 1, true)), low(l.foldedDock(start(), 0, true)), low(solo)],
            solo: [l.soloDock(solo), p.shownTabs(solo), one(solo)],
            soloKept: p.conformDocks(solo, ids, fallback).solo,
            soloBack: [l.soloDock(l.backToDocks(solo)), p.shownTabs(l.backToDocks(solo))],
            soloOther: l.pickedTab(solo, 0, 'a').solo && p.conformDocks(l.pickedTab(solo, 0, 'a'), ids, fallback).solo || null,
            soloElsewhere: p.showTab(solo, 'd').solo || null,
            soloOneDock: l.soloDock(l.showTab({ docks: [{ tabs: ids, active: 'a' }] }, 'b', true)),
            soloMenu: l.dockMenuItems(solo, 'b', true)[0].label + ' / ' + l.dockMenuItems(start(), 'b', true)[0].label,
            soloPicked: l.soloDock(l.pickedFromDockMenu(start(), 'b', 'solo')),
            empty: one(start()),
            mended: one(p.conformDocks({ docks: [{ tabs: ['x', 'b', 'b'], active: 'x' }, { tabs: [] }] }, ids, fallback)),
            within: one(p.moveTab(start(), 'b', { dock: 0, at: 0 })),
            across: one(p.moveTab(start(), 'a', { dock: 1, at: 1 })),
            emptied: one(p.moveTab(p.moveTab(start(), 'a', { dock: 1 }), 'b', { dock: 1 })),
            fresh: one(p.moveTab(start(), 'd', { newDock: 0 })),
            shown: p.shownTabs(p.showTab({ ...start(), folded: true }, 'd')),
          };
        }"""
    )
    assert out == {
        # One dock open at a time: the front tab's, else the first; folding the open one opens the other.
        "low": [["+a", "-c"], ["-a", "+d"], ["-a", "+c"], ["-a", "+c"], ["+b", "+c"]],
        "empty": ["ab:a", "cd:c"],
        "mended": ["bacd:b"],
        "within": ["ba:b", "cd:c"],
        "across": ["b:b", "cad:a"],
        "emptied": ["cdab:b"],
        "fresh": ["d:d", "ab:a", "c:c"],
        "shown": ["a", "d"],
        # A solo tab has the column; the docks themselves are as they were, so going back restores them.
        "solo": [0, ["b"], ["ab:b", "cd:c"]],
        "soloKept": "b",
        "soloBack": [-1, ["b", "c"]],
        "soloOther": None,
        "soloElsewhere": None,
        "soloOneDock": -1,
        "soloMenu": "back among the docks / take the whole column",
        "soloPicked": 0,
    }


def test_the_colours_tab_takes_the_whole_column_and_gives_it_back(workbench, page, tmp_path):
    """Make from canvas 2026-11-15, 5B: the colour work is long, so its tab has the panel's height."""
    page.set_viewport_size(TALL)
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    tab(panel, "colours").wait_for()
    assert len(docks(panel)) == 2

    with page.expect_request("**/preferences"):
        tab(panel, "colours").click()
    expect(panel.locator(".ptabs-dock")).to_have_count(1)
    expect(panel.locator(".colours-section")).to_be_visible()
    whole = panel.locator(".ptabs-docks").bounding_box()["height"]
    assert panel.locator(".ptabs-dock").bounding_box()["height"] >= whole - 2
    back = panel.get_by_role("button", name="back to two docks")
    # Remembered with the layout.
    page.reload()
    expect(panel.locator(".ptabs-dock")).to_have_count(1)

    back.click()
    assert docks(panel) == [
        ["background", "strays", "selection", "colours"],
        ["size", "anchors", "history", "versions"],
    ]
    expect(tab(panel, "colours")).to_have_attribute("aria-selected", "true")
    expect(tab(panel, "size")).to_have_attribute("aria-selected", "true")
    # Its menu takes the column again; another tab of its dock picked, the docks share it.
    tab(panel, "colours").click(button="right")
    page.get_by_role("menuitem", name="take the whole column").click()
    expect(panel.locator(".ptabs-dock")).to_have_count(1)
    tab(panel, "background").click()
    expect(panel.locator(".ptabs-dock")).to_have_count(2)
