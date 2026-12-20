"""Edit's properties panel: docks of tabs (ui/panel_tabs.tsx), each dock showing its one tab, the tabs
moved by their menu or by a drag, folded, remembered; a dot on a tab holding something live; the
scope row at the head of a tab that acts on frames."""

from __future__ import annotations

import re

from conftest import SIZE, choose, chosen, method_tile, open_section
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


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
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    expect(method_tile(panel, "smooth")).to_have_attribute("aria-pressed", "true")
    assert docks(panel) == [
        ["background", "selection", "colours"],
        ["size", "anchors", "frames", "history", "versions"],
    ]
    # Background and size are both on screen: nothing closes when another opens.
    expect(tab(panel, "background")).to_have_attribute("aria-selected", "true")
    expect(tab(panel, "size")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".size-section")).to_be_visible()
    # Each tab says what it is set to on hover, as a folded section's head did.
    expect(tab(panel, "selection")).to_have_attribute("title", "none · band 1px")
    expect(tab(panel, "size")).to_have_attribute("title", "source size")
    expect(tab(panel, "frames")).to_have_attribute("title", "0/2 cleaned")
    # The anchors tab's amber dot: this frame has none.
    expect(tab(panel, "anchors")).to_have_attribute("title", "none yet · this frame has no anchors")
    expect(tab(panel, "anchors").locator(".ptabs-dot.warn")).to_have_count(1)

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
    expect(panel.get_by_role("button", name=re.compile(r"^save & continue"))).to_be_visible()


def test_a_tab_moves_by_its_menu_and_by_a_drag_and_the_layout_is_remembered(
    workbench, page, tmp_path
):
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    tab(panel, "history").wait_for()

    # Right-click: up into the first dock, where it is the tab shown.
    tab(panel, "history").click(button="right")
    page.get_by_role("menuitem", name="move to the dock above").click()
    assert docks(panel) == [
        ["background", "selection", "colours", "history"],
        ["size", "anchors", "frames", "versions"],
    ]
    expect(tab(panel, "history")).to_have_attribute("aria-selected", "true")

    # The keyboard: shift+F10 on a focused tab opens the same menu; a new dock under its own.
    tab(panel, "frames").focus()
    page.keyboard.press("Shift+F10")
    # The lit row is the menu's active descendant; Esc gives the focus back to the tab.
    menu = page.get_by_role("menu")
    expect(menu).to_have_attribute("aria-activedescendant", re.compile(r"^ctx-menu-\d+-\d+$"))
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)
    expect(tab(panel, "frames")).to_be_focused()
    page.keyboard.press("Shift+F10")
    page.get_by_role("menuitem", name="move to a new dock").click()
    assert docks(panel) == [
        ["background", "selection", "colours", "history"],
        ["size", "anchors", "versions"],
        ["frames"],
    ]

    # A drag onto another strip puts the tab there; a dock it leaves empty goes.
    tab(panel, "frames").drag_to(tab(panel, "size"))
    assert docks(panel) == [
        ["background", "selection", "colours", "history"],
        ["frames", "size", "anchors", "versions"],
    ]
    # A drag onto the bar between two docks makes a dock there.
    tab(panel, "selection").drag_to(panel.locator('.ptabs-gap[data-gap="1"]'))
    assert docks(panel) == [
        ["background", "colours", "history"],
        ["selection"],
        ["frames", "size", "anchors", "versions"],
    ]

    with page.expect_request("**/preferences"):
        tab(panel, "anchors").click()
    page.reload()
    panel = page.locator(".edit-panel")
    tab(panel, "anchors").wait_for()
    assert docks(panel) == [
        ["background", "colours", "history"],
        ["selection"],
        ["frames", "size", "anchors", "versions"],
    ]
    expect(tab(panel, "anchors")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".anchors-section")).to_be_visible()


def test_docks_and_the_panel_fold_and_tabs_that_do_not_fit_wait_behind_more(
    workbench, page, tmp_path
):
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
    expect(panel.get_by_role("button", name=re.compile(r"^save & continue"))).to_be_visible()
    panel.get_by_role("button", name="selection", exact=True).click()
    expect(tab(panel, "selection")).to_have_attribute("aria-selected", "true")
    expect(panel.locator(".selection-section")).to_be_visible()

    # Every tab in one dock: the strip cannot hold eight, the rest wait behind ».
    for name in ("size", "anchors", "frames", "history", "versions"):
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


def test_the_scope_row_is_the_batch_the_filmstrip_checks(workbench, page, tmp_path):
    sprite_set(workbench, tmp_path, count=3)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    count = page.locator(".filmstrip .film-count")
    scope = panel.get_by_role("group", name="work on")
    expect(scope.get_by_role("button", name="this frame")).to_have_attribute("aria-pressed", "true")
    expect(scope.get_by_role("button", name="checked 0")).to_be_disabled()

    scope.get_by_role("button", name="all 3").click()
    expect(count).to_have_text("3/3 checked")
    expect(panel.get_by_role("button", name="remove background")).to_contain_text("from 3 frames")
    scope.get_by_role("button", name="this frame").click()
    expect(count).to_have_text("0/3 checked")

    # Two checked on the strip: the row says so, and gives them back after "this frame".
    page.locator(".film-tile .tile-check").nth(1).click()
    page.locator(".film-tile .tile-check").nth(2).click()
    expect(scope.get_by_role("button", name="checked 2")).to_have_attribute("aria-pressed", "true")
    scope.get_by_role("button", name="this frame").click()
    expect(count).to_have_text("0/3 checked")
    scope.get_by_role("button", name="checked 2").click()
    expect(count).to_have_text("2/3 checked")

    # The frames tab checks them too, and the anchors' row is the anchors tool's "apply to".
    open_section(panel, "frames")
    panel.get_by_role("button", name="check uncleaned").click()
    expect(count).to_have_text("3/3 checked")
    open_section(panel, "anchors")
    panel.get_by_role("group", name="place marks on").get_by_role("button", name="all 3").click()
    page.keyboard.press("a")
    apply = page.locator(".edit-options").get_by_role("button", name="all frames")
    expect(apply).to_have_attribute("aria-pressed", "true")


def test_the_seldom_touched_knobs_wait_behind_more_and_the_saved_size_chip_shows_size(
    workbench, page, tmp_path
):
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
    open_section(panel, "history")
    expect(panel.get_by_label(SIZE)).to_have_count(0)
    page.locator(".hud-chip.saved-size").click()
    expect(chosen(panel, SIZE)).to_have_attribute("data-value", "32")
    # The chip sits on the canvas; clicking it must not have painted a stroke.
    open_section(panel, "history")
    expect(panel.locator(".history-item")).to_have_count(1)


def test_the_filmstrip_checks_every_frame_whatever_tab_is_shown_and_ctrl_a_does_the_same(
    workbench, page, tmp_path
):
    sprite_set(workbench, tmp_path, count=3)
    open_stage(page, workbench, "edit")
    strip = page.locator(".filmstrip")
    count = strip.locator(".film-count")
    expect(count).to_have_text("0/3 checked")
    expect(strip.get_by_role("button", name="deselect")).to_be_disabled()

    expect(page.locator(".edit-panel").get_by_role("group", name="method")).to_be_visible()
    strip.get_by_role("button", name="select all").click()
    expect(count).to_have_text("3/3 checked")
    expect(strip.locator(".tile-check.on")).to_have_count(3)
    expect(page.locator(".hud-chip.batch")).to_have_text("batch · 3 frames")
    expect(strip.get_by_role("button", name="select all")).to_be_disabled()

    strip.get_by_role("button", name="deselect").click()
    expect(count).to_have_text("0/3 checked")
    page.keyboard.press("Control+a")
    expect(count).to_have_text("3/3 checked")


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
          return {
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
        ["background", "selection", "colours"],
        ["size", "anchors", "frames", "history", "versions"],
    ]
    expect(tab(panel, "colours")).to_have_attribute("aria-selected", "true")
    expect(tab(panel, "size")).to_have_attribute("aria-selected", "true")
    # Its menu takes the column again; another tab of its dock picked, the docks share it.
    tab(panel, "colours").click(button="right")
    page.get_by_role("menuitem", name="take the whole column").click()
    expect(panel.locator(".ptabs-dock")).to_have_count(1)
    tab(panel, "background").click()
    expect(panel.locator(".ptabs-dock")).to_have_count(2)
