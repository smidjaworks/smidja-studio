"""Likeness on held renders, on the page: "check they match" in the build hand-off sheet,
and the gallery's "by look" groups."""

from __future__ import annotations

import json
import re

from playwright.sync_api import expect

from conftest import FakeCompleter, get_json, post_json


class _SaysTheSecondIsOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps({"odd": [{"frame": 2, "reason": "eyes closed, no ornament"}], "agree": "face and outfit"})


class _TwoLooks(FakeCompleter):
    def complete(self, messages):
        return json.dumps({"groups": [
            {"pictures": [1, 3, 4], "summary": "red dress, eyes open"},
            {"pictures": [2], "summary": "eyes closed, no ornament"},
        ]})


def _rendered(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 4})
    post_json(workbench.base, "/prompts/save", {})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in made["images"]]


def test_the_hand_off_sheet_checks_the_renders_and_an_odd_one_can_be_left_out(workbench, page):
    _rendered(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    page.goto(f"{workbench.base}/?stage=gallery")
    for k in range(4):
        page.locator(".gallery-tile").nth(k).get_by_role("button", name="select for bulk marks").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()
    sheet = page.get_by_role("dialog", name="build sprites")
    expect(sheet.locator(".dialog-header")).to_contain_text("build sprites from 4 images")

    check = sheet.get_by_role("region", name="do they match")
    check.get_by_role("button", name="check they match").click()
    expect(sheet.locator(".lk-same")).to_have_count(3)
    expect(sheet.locator(".lk-differs")).to_have_count(1)
    expect(sheet.locator(".lk-reason")).to_have_text("eyes closed, no ornament")
    expect(check.locator(".lk-summary")).to_contain_text(
        "3 of 4 look like the same character · they agree on face and outfit · checked with describe-qwen3vl.json")

    sheet.get_by_role("button", name="leave out").click()
    expect(sheet.locator(".dialog-header")).to_contain_text("build sprites from 3 images")
    expect(sheet.locator(".handoff-frames li")).to_have_count(3)
    expect(sheet.locator(".lk-out")).to_contain_text("1 left out")

    sheet.get_by_role("button", name=re.compile("^build and open")).click()
    expect(sheet).to_have_count(0)
    sets = get_json(workbench.base, "/build/frames/sets")["sets"]
    assert [s["count"] for s in sets] == [3]
    assert page.problems == []


def test_fewer_than_three_renders_cannot_be_checked_and_say_why(workbench, page):
    _rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    for k in range(2):
        page.locator(".gallery-tile").nth(k).get_by_role("button", name="select for bulk marks").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()
    check = page.get_by_role("dialog", name="build sprites").get_by_role("region", name="do they match")

    expect(check.get_by_role("button", name="check they match")).to_be_disabled()
    expect(check).to_contain_text("there must be at least 3 images to compare")
    assert page.problems == []


def test_the_gallery_groups_renders_by_look_keeps_a_group_merges_and_remembers(workbench, page):
    ids = _rendered(workbench)
    workbench.fakes.llm = _TwoLooks
    page.goto(f"{workbench.base}/?stage=gallery")
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()

    looks = page.get_by_role("region", name="by look")
    looks.get_by_role("button", name=f"group {len(ids)} by look").click()
    a = looks.get_by_role("region", name="look A")
    expect(a.locator(".look-summary")).to_have_text("3 images · red dress, eyes open")
    expect(a.locator(".gallery-tile")).to_have_count(3)
    expect(looks.get_by_role("region", name="look B")).to_contain_text("eyes closed, no ornament")
    # The pictures the model left out are not lost: they are a group of their own.
    expect(looks.get_by_role("region", name="look C")).to_contain_text("not placed by the model")

    a.get_by_role("button", name="keep all 3").click()
    expect(page.locator(".stage-head .count")).to_have_text("3 kept")

    looks.get_by_role("region", name="look B").get_by_role("button", name="merge into A").click()
    expect(a.locator(".gallery-tile")).to_have_count(4)

    page.reload()
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    expect(page.get_by_role("region", name="look A").locator(".gallery-tile")).to_have_count(4)
    expect(page.get_by_role("region", name="by look")).to_contain_text("grouped with describe-qwen3vl.json")
    assert page.problems == []


def test_each_look_tags_its_renders_which_can_be_filtered_renamed_and_merged(workbench, page):
    ids = _rendered(workbench)
    workbench.fakes.llm = _TwoLooks
    page.goto(f"{workbench.base}/?stage=gallery")
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    looks.get_by_role("button", name=f"group {len(ids)} by look").click()

    a = looks.get_by_role("region", name="look A")
    expect(a.get_by_role("button", name="tag look-a, rename it")).to_be_visible()
    expect(a.locator(".gallery-tile .tag-chip")).to_have_text(["look-a"] * 3)

    # The tag is a tag like any other: the filter finds the look in the plain grid too.
    page.get_by_role("group", name="layout").get_by_role("button", name="grid").click()
    tags = page.get_by_role("group", name="filter by star and tag")
    tags.get_by_role("button", name="look-a 3").click()
    expect(page.locator(".gallery-tile")).to_have_count(3)
    tags.get_by_role("button", name="look-a 3").click()

    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    a.get_by_role("button", name="tag look-a, rename it").click()
    rename = a.get_by_label("the look's tag")
    rename.fill("red-dress")
    rename.press("Enter")
    expect(a.locator(".gallery-tile .tag-chip")).to_have_text(["red-dress"] * 3)

    looks.get_by_role("region", name="look B").get_by_role("button", name="merge into A").click()
    expect(a.locator(".gallery-tile .tag-chip")).to_have_text(["red-dress"] * 4)
    assert page.problems == []
