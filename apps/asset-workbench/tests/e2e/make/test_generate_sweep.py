"""The sweep row of the generate step, and the gallery's "by sweep" layout that shows its cells."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_assets, open_stage, seed_prompts


def test_a_sweep_is_started_from_the_generate_step_and_laid_out_by_sweep_in_the_gallery(
    workbench, page
):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")
    bar = page.get_by_role("region", name="sweep")
    expect(bar).to_contain_text("off")
    bar.get_by_role("button", name=re.compile(r"^sweep\s+off")).click()

    bar.get_by_role("combobox", name="sweep setting 1", exact=True).click()
    page.get_by_role("option", name="cfg").first.click()
    bar.get_by_label("sweep values 1").fill("3, 5, 7")
    expect(bar).to_contain_text("3 combinations")
    # the folded line says what varies, in the accent that marks a fold away from its default
    expect(bar.locator(".fold-sum")).to_have_text("cfg 3, 5, 7")
    expect(bar.locator(".fold-sum")).to_have_class(re.compile(r"\bchanged\b"))
    bar.get_by_role("button", name="sweep 3", exact=True).click()

    eventually(
        lambda: (
            len(
                [
                    i
                    for i in get_json(workbench.base, "/generate/images.json")["images"]
                    if i["params"].get("sweep")
                ]
            )
            >= 3
        )
    )
    open_assets(page, workbench)
    page.get_by_role("button", name="by sweep").click()
    expect(page.get_by_role("region", name="sweep").first).to_contain_text("cfg")
    expect(page.get_by_label("cfg 5")).to_be_visible()
