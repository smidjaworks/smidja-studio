"""Likeness on held renders, on the page: "check they match" in the build hand-off sheet,
and the gallery's "by look" groups."""

from __future__ import annotations

import json
import re

from conftest import FakeCompleter, get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import open_assets


class _SaysTheSecondIsOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps(
            {
                "odd": [{"frame": 2, "reason": "eyes closed, no ornament"}],
                "agree": "face and outfit",
            }
        )


class _TwoLooks(FakeCompleter):
    def complete(self, messages):
        return json.dumps(
            {
                "groups": [
                    {"pictures": [1, 3, 4], "summary": "red dress, eyes open"},
                    {"pictures": [2], "summary": "eyes closed, no ornament"},
                ]
            }
        )


def _rendered(workbench):
    seed_prompts(workbench, 4)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in made["images"]]


def test_the_hand_off_sheet_checks_the_renders_and_an_odd_one_can_be_left_out(workbench, page):
    _rendered(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    open_assets(page, workbench)
    for k in range(4):
        page.locator(".gallery-tile").nth(k).locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("button", name=re.compile("build sprites")).click()
    # The bar builds; the check that they match is the dialog's, under other ways….
    page.get_by_role("group", name="a frame set from the selection").get_by_role(
        "button", name="other ways…"
    ).click()
    sheet = page.get_by_role("dialog", name="build sprites")
    expect(sheet.locator(".dialog-header")).to_contain_text("build sprites from 4 images")

    # D9: the frames are the pickers' grid on the left, the decisions the column on the right.
    frames = sheet.get_by_role("region", name="the frames")
    expect(frames.locator(".ptile")).to_have_count(4)
    expect(sheet.locator(".dialog-outcome")).to_contain_text(
        "4 frames in a new set · the renders stay where they are"
    )

    check = sheet.get_by_role("region", name="do they match")
    check.get_by_role("button", name="check they match").click()
    # The one that differs is marked where it stands; "differ" beside the count shows only it.
    expect(frames.locator(".ptile .lk-differs")).to_have_count(1)
    expect(check.locator(".lk-summary")).to_contain_text(
        "3 of 4 look like the same character · they agree on face and outfit · checked with describe-qwen3vl.json"
    )
    which = frames.get_by_role("group", name="which frames")
    which.get_by_role("button", name=re.compile("^differ")).click()
    expect(frames.locator(".ptile")).to_have_count(1)
    expect(frames.locator(".lk-reason")).to_have_text("eyes closed, no ornament")

    frames.get_by_role("button", name="leave out").click()
    expect(sheet.locator(".dialog-header")).to_contain_text("build sprites from 3 images")
    expect(frames.locator(".ptile")).to_have_count(3)
    expect(frames.get_by_role("group", name="which frames")).to_have_count(0)
    expect(sheet.locator(".lk-out")).to_contain_text("1 left out")

    sheet.get_by_role("button", name="build the set").click()
    expect(sheet).to_have_count(0)
    sets = get_json(workbench.base, "/build/frames/sets")["sets"]
    assert [s["count"] for s in sets] == [3]


def test_fewer_than_three_renders_cannot_be_checked_and_say_why(workbench, page):
    _rendered(workbench)
    open_assets(page, workbench)
    for k in range(2):
        page.locator(".gallery-tile").nth(k).locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("button", name=re.compile("build sprites")).click()
    # The bar builds; the check that they match is the dialog's, under other ways….
    page.get_by_role("group", name="a frame set from the selection").get_by_role(
        "button", name="other ways…"
    ).click()
    check = page.get_by_role("dialog", name="build sprites").get_by_role(
        "region", name="do they match"
    )

    expect(check.get_by_role("button", name="check they match")).to_be_disabled()
    expect(check).to_contain_text("there must be at least 3 images to compare")


def test_more_than_32_renders_are_checked_in_even_batches_until_all_are_read(workbench, page):
    _rendered_many(workbench, 5)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.locator(".thumb img").click()
    page.keyboard.press("Control+a")
    page.get_by_role("button", name=re.compile("build sprites")).click()
    page.get_by_role("group", name="a frame set from the selection").get_by_role(
        "button", name="other ways…"
    ).click()
    sheet = page.get_by_role("dialog", name="build sprites")
    check = sheet.get_by_role("region", name="do they match")
    # No describe pipeline to choose: the game's default one reads them.
    expect(check.get_by_role("combobox")).to_have_count(0)

    asked: list[list[str]] = []
    page.on(
        "request",
        lambda r: (
            asked.append(json.loads(r.post_data)["ids"])
            if r.url.endswith("/generate/likeness")
            else None
        ),
    )
    check.get_by_role("button", name="check they match").click()
    expect(check.locator(".lk-summary")).to_contain_text("38 of 40 look like the same character")
    assert [len(ids) for ids in asked] == [20, 20]
    assert len({i for ids in asked for i in ids}) == 40


def test_the_gallery_groups_renders_by_look_keeps_a_group_merges_and_remembers(workbench, page):
    ids = _rendered(workbench)
    workbench.fakes.llm = _TwoLooks
    open_assets(page, workbench)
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
    expect(page.locator(".page-head .count")).to_contain_text("· 3 kept")

    looks.get_by_role("region", name="look B").get_by_role("button", name="merge into A").click()
    expect(a.locator(".gallery-tile")).to_have_count(4)

    page.reload()
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    expect(page.get_by_role("region", name="look A").locator(".gallery-tile")).to_have_count(4)
    expect(page.get_by_role("region", name="by look")).to_contain_text(
        "grouped with describe-qwen3vl.json"
    )


def test_each_look_tags_its_renders_which_can_be_filtered_renamed_and_merged(workbench, page):
    ids = _rendered(workbench)
    workbench.fakes.llm = _TwoLooks
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    looks.get_by_role("button", name=f"group {len(ids)} by look").click()

    a = looks.get_by_role("region", name="look A")
    expect(a.get_by_role("button", name="tag look-a, rename it")).to_be_visible()
    expect(a.locator(".gallery-tile .tag-chip")).to_have_text(["look-a"] * 3)

    # The tag is a tag like any other: the filter finds the look in the plain grid too.
    page.get_by_role("group", name="layout").get_by_role("button", name="grid").click()
    search = page.get_by_role("combobox", name="search the assets")
    search.fill("tag:look-a ")
    expect(page.locator(".gallery-tile")).to_have_count(3)
    page.get_by_role("button", name="remove tag:look-a").click()

    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    a.get_by_role("button", name="tag look-a, rename it").click()
    rename = a.get_by_label("the look's tag")
    rename.fill("red-dress")
    rename.press("Enter")
    expect(a.locator(".gallery-tile .tag-chip")).to_have_text(["red-dress"] * 3)

    looks.get_by_role("region", name="look B").get_by_role("button", name="merge into A").click()
    expect(a.locator(".gallery-tile .tag-chip")).to_have_text(["red-dress"] * 4)


class _TaggedLooks(FakeCompleter):
    def complete(self, messages):
        return json.dumps(
            {
                "groups": [
                    {
                        "pictures": [1, 3, 4],
                        "summary": "red dress",
                        "name": "fox noble",
                        "tags": ["red hair", "blue robe", "wine glass"],
                    },
                    {"pictures": [2], "summary": "eyes closed", "tags": ["purple hair"]},
                ]
            }
        )


def _render_tags(workbench):
    return {i["id"]: i["tags"] for i in get_json(workbench.base, "/generate/images.json")["images"]}


def test_a_looks_tags_are_struck_kept_added_and_applied_in_its_head(workbench, page):
    ids = _rendered(workbench)
    workbench.fakes.llm = _TaggedLooks
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    looks.get_by_role("button", name=f"group {len(ids)} by look").click()

    noble = looks.get_by_role("region", name="fox noble")
    chips = noble.get_by_role("group", name="kept and struck tags")
    expect(chips.locator(".tag-chip.live")).to_have_text(["red hair", "blue robe", "wine glass"])
    expect(chips).not_to_contain_text("changes not applied")

    chips.get_by_role("button", name="strike tag wine glass").click()
    expect(chips.locator(".tag-chip.struck")).to_have_text("wine glass")
    expect(chips).to_contain_text("1 change not applied")
    chips.get_by_label("add a tag to this look").fill("White Tail")
    chips.get_by_label("add a tag to this look").press("Enter")
    expect(chips).to_contain_text("2 changes not applied")
    # Nothing is on the pictures before "apply".
    assert "white tail" not in _render_tags(workbench)[ids[0]]

    chips.get_by_role("button", name="apply to 3").click()
    expect(chips).not_to_contain_text("not applied")
    tags = _render_tags(workbench)
    assert tags[ids[0]] == ["look-a", "red hair", "blue robe", "white tail"]
    assert tags[ids[1]] == ["look-b", "purple hair"]
    # The struck tag stays in the head, to be taken back.
    chips.get_by_role("button", name="keep tag wine glass").click()
    expect(chips).to_contain_text("1 change not applied")
    chips.get_by_role("button", name="strike tag wine glass").click()
    expect(chips).not_to_contain_text("not applied")

    noble.get_by_role("button", name="fox noble, rename it").click()
    rename = noble.get_by_label("the look's name")
    rename.fill("fox queen")
    rename.press("Enter")
    expect(looks.get_by_role("region", name="fox queen")).to_be_visible()
    saved = get_json(workbench.base, "/gallery/looks")["looks"]["groups"][0]
    assert (saved["name"], saved["struck"]) == ("fox queen", ["wine glass"])


def _rendered_many(workbench, rounds):
    seed_prompts(workbench)
    for _ in range(rounds):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})


def _asked_ids(request):
    return json.loads(request.post_data)["ids"]


def test_the_renders_are_shown_before_grouping_and_the_ticked_ones_are_what_is_grouped(
    workbench, page
):
    _rendered_many(workbench, 1)
    workbench.fakes.llm = _TwoLooks
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    expect(looks.locator(".gallery-tile")).to_have_count(8)
    expect(looks.get_by_role("button", name="group 8 by look")).to_be_enabled()

    for k in range(4):
        looks.locator(".gallery-tile").nth(k).locator(".thumb img").click(modifiers=["Control"])
    expect(looks.locator(".gallery-tile.picked")).to_have_count(4)
    ticked = [t.get_attribute("data-at") for t in looks.locator(".gallery-tile.picked").all()]
    assert ticked == ["0", "1", "2", "3"]
    expect(looks).to_contain_text("8 shown, 4 ticked")

    with page.expect_request(
        lambda r: r.url.endswith("/gallery/looks") and r.method == "POST"
    ) as asked:
        looks.get_by_role("button", name="group the 4 selected by look").click()
    assert len(_asked_ids(asked.value)) == 4
    expect(page.get_by_role("region", name="look A")).to_be_visible()


def test_one_or_two_ticked_renders_cannot_be_grouped_and_say_how_to_go_on(workbench, page):
    _rendered_many(workbench, 1)
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    for k in range(2):
        looks.locator(".gallery-tile").nth(k).locator(".thumb img").click(modifiers=["Control"])

    expect(looks.get_by_role("button", name="group the 2 selected by look")).to_be_disabled()
    expect(looks).to_contain_text("tick 1 more, or deselect them")
    looks.get_by_role("button", name="deselect").click()
    expect(looks.get_by_role("button", name="group 8 by look")).to_be_enabled()


class _HalvesThem(FakeCompleter):
    def complete(self, messages):
        count = len(re.findall(r"^picture \d+:$", messages[1]["content"], re.MULTILINE))
        half = count // 2
        return json.dumps(
            {
                "groups": [
                    {"pictures": list(range(1, half + 1)), "summary": "red dress"},
                    {"pictures": list(range(half + 1, count + 1)), "summary": "blue cape"},
                ]
            }
        )


def test_more_than_32_shown_are_grouped_together_in_one_run(workbench, page):
    _rendered_many(workbench, 5)
    workbench.fakes.llm = _HalvesThem
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    expect(looks).to_contain_text("40 shown")
    expect(looks).not_to_contain_text("left for the next run")

    with page.expect_request(
        lambda r: r.url.endswith("/gallery/looks") and r.method == "POST"
    ) as asked:
        looks.get_by_role("button", name="group 40 by look").click()
    assert len(_asked_ids(asked.value)) == 40
    expect(page.get_by_role("region", name="look A")).to_contain_text("20 images")
    expect(page.get_by_role("region", name="look B")).to_contain_text("20 images")
    expect(page.get_by_role("region", name="not grouped yet")).to_have_count(0)


def test_more_than_32_ticked_are_all_grouped(workbench, page):
    _rendered_many(workbench, 5)
    workbench.fakes.llm = _HalvesThem
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    tiles = looks.locator(".gallery-tile")
    tiles.nth(0).locator(".thumb img").click()
    # The details pane narrows the grid, so the 36th is drawn only once it is near the view.
    tiles.nth(35).scroll_into_view_if_needed()
    tiles.nth(35).locator(".thumb img").click(modifiers=["Shift"])
    expect(looks).to_contain_text("40 shown, 36 ticked")

    with page.expect_request(
        lambda r: r.url.endswith("/gallery/looks") and r.method == "POST"
    ) as asked:
        looks.get_by_role("button", name="group the 36 selected by look").click()
    assert len(_asked_ids(asked.value)) == 36
    expect(page.get_by_role("region", name="look A")).to_contain_text("18 images")
    expect(page.get_by_role("region", name="not grouped yet")).to_contain_text("4 images")


class _FilesTheNew(FakeCompleter):
    def complete(self, messages):
        if "The new pictures" in messages[1]["content"]:
            return json.dumps({"groups": [{"look": 2, "pictures": [1, 2], "summary": ""}]})
        return _TwoLooks.complete(self, messages)


def test_renders_not_grouped_yet_are_added_to_the_looks_that_exist(workbench, page):
    _rendered_many(workbench, 1)
    workbench.fakes.llm = _FilesTheNew
    open_assets(page, workbench)
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    looks = page.get_by_role("region", name="by look")
    for k in range(4):
        looks.locator(".gallery-tile").nth(k).locator(".thumb img").click(modifiers=["Control"])
    looks.get_by_role("button", name="group the 4 selected by look").click()
    expect(page.get_by_role("region", name="look A")).to_be_visible()
    later = page.get_by_role("region", name="not grouped yet")
    expect(later).to_contain_text("4 images")

    with page.expect_request(
        lambda r: r.url.endswith("/gallery/looks") and r.method == "POST"
    ) as asked:
        later.get_by_role("button", name="add these 4 to the looks").click()
    assert json.loads(asked.value.post_data)["add"] is True
    # Two of the four went under look 2 (which had one); the two the model placed nowhere are
    # kept in view as the group it could not place, not left in "not grouped yet".
    expect(page.get_by_role("region", name="look B")).to_contain_text("3 images")
    expect(page.get_by_role("region", name="look C")).to_contain_text("not placed by the model")
    expect(page.get_by_role("region", name="not grouped yet")).to_have_count(0)
