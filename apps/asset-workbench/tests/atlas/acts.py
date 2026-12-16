"""Small steps a state takes on the page before it is frozen, composed in states.py.

Each returns an `Act`, a function of the page, so a state reads as what a person does:
`chain(button("this set"), item("rename set"))`.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from playwright.sync_api import Locator, Page

Act = Callable[[Page], None]
Name = str | re.Pattern[str]


def _scope(page: Page, within: str | None) -> Page | Locator:
    return page.locator(within).first if within else page


def chain(*acts: Act) -> Act:
    def run(page: Page) -> None:
        for act in acts:
            act(page)
            page.wait_for_timeout(250)

    return run


def click(selector: str, nth: int = 0, **options) -> Act:
    return lambda page: page.locator(selector).nth(nth).click(**options)


def hover(selector: str) -> Act:
    return lambda page: page.locator(selector).first.hover()


def dblclick(selector: str) -> Act:
    return lambda page: page.locator(selector).first.dblclick()


def rclick(selector: str, nth: int = 0, has_text: str | None = None) -> Act:
    def run(page: Page) -> None:
        found = page.locator(selector, has_text=has_text) if has_text else page.locator(selector)
        found.nth(nth).click(button="right")

    return run


def rclick_at(selector: str, x: int, y: int) -> Act:
    return lambda page: page.locator(selector).first.click(
        button="right", position={"x": x, "y": y}
    )


def button(name: Name, within: str | None = None, exact: bool = False) -> Act:
    return lambda page: (
        _scope(page, within).get_by_role("button", name=name, exact=exact).first.click()
    )


def item(name: Name) -> Act:
    """A menu's item: the menu is open (a ContextMenu answers mousedown as well as click)."""
    return lambda page: page.get_by_role("menuitem", name=name).first.click()


def tab(name: Name, within: str | None = None) -> Act:
    return lambda page: (
        _scope(page, within)
        .get_by_role("tab", name=name, exact=isinstance(name, str))
        .first.click()
    )


def segment(group: str, name: Name) -> Act:
    return lambda page: (
        page.get_by_role("group", name=group).get_by_role("button", name=name).first.click()
    )


def key(keys: str) -> Act:
    return lambda page: page.keyboard.press(keys)


def fill(label: str, text: str) -> Act:
    return lambda page: page.get_by_label(label).first.fill(text)


def wait(selector: str) -> Act:
    return lambda page: page.locator(selector).first.wait_for()


def select_tiles(selector: str, count: int) -> Act:
    def run(page: Page) -> None:
        for n in range(count):
            # A tile under the pointer grows its buttons, so it never counts as "stable".
            page.locator(selector).nth(n).click(modifiers=["Control"] if n else [], force=True)

    return run


def evaluate(script: str) -> Act:
    return lambda page: page.evaluate(script)


def frame_set(name: str) -> Act:
    """Make the frame set `name` the current one, through the set bar's picker."""
    return chain(
        lambda page: page.get_by_role("combobox", name="frame set").click(),
        lambda page: page.get_by_role(
            "option", name=re.compile(f"^{re.escape(name)} ·")
        ).first.click(),
    )
