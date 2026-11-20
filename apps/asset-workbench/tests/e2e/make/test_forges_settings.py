"""Forges in settings › LLM (docs/spec/sections/prompts.md#forges): the built-in ones listed, a
forge file read and shown before it is added, added with an "imported" mark and offered as a
target model, then removed; a file that is no forge says why."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.core.test_shell import open_settings

FLUX = """+++
id = "flux"
name = "FLUX.1"
description = "one paragraph per prompt"
kind = "image"
+++
# FLUX.1 output contract

Write one paragraph per prompt.
"""


def _forges(dialog):
    return dialog.get_by_role("list", name="forges")


def test_a_forge_is_read_added_offered_and_removed(workbench, page, tmp_path):
    forge = tmp_path / "flux.md"
    forge.write_text(FLUX, encoding="utf-8")
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    rows = _forges(dialog).locator("li")
    expect(rows).to_have_count(3)
    expect(rows.first).to_contain_text("Qwen image")

    dialog.get_by_label("a forge file to import").set_input_files(str(forge))
    preview = page.get_by_role("dialog", name="add the forge FLUX.1?")
    expect(preview).to_contain_text("flux")
    expect(preview.get_by_label("its rules")).to_have_value(re.compile("Write one paragraph"))
    preview.get_by_role("button", name="add forge").click()

    expect(preview).to_have_count(0)
    expect(rows).to_have_count(4)
    expect(rows.last).to_contain_text("FLUX.1")
    expect(rows.last.locator(".list-row-kind")).to_have_text("imported")
    dialog.get_by_role("combobox", name="writes prompts for").click()
    expect(page.get_by_role("option", name=re.compile("^FLUX.1"))).to_be_visible()
    page.keyboard.press("Escape")

    rows.last.get_by_role("button", name="remove FLUX.1").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove").click()
    expect(rows).to_have_count(3)


@pytest.mark.allow_problems  # the file is refused on purpose (forge.no_front_matter)
def test_a_file_that_is_no_forge_says_why(workbench, page, tmp_path):
    skill = tmp_path / "SKILL.md"
    skill.write_text("---\nname: a-skill\n---\n# A skill\n", encoding="utf-8")
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")

    dialog.get_by_label("a forge file to import").set_input_files(str(skill))

    expect(page.locator(".toast.error")).to_contain_text(
        "SKILL.md does not open with front matter between +++ lines"
    )
    expect(_forges(dialog).locator("li")).to_have_count(3)
