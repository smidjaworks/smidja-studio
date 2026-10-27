"""A refine loop runs on the server, so the page coming and going does not stop it: a round
under way when the page reloads is still shown under way and ends with its proposal on the
row, and a round a stopped server cut off is offered to resume."""

from __future__ import annotations

import json

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import (
    Proposes,
    choose_pipeline,
    hold_the_refine_render,
    open_refine,
    open_stage,
    seed_prompts,
)


def test_a_round_under_way_survives_a_reload_and_ends_with_its_proposal_on_the_row(workbench, page):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)

    page.reload()
    row = page.locator(".prow").first
    expect(row.get_by_role("status", name="refining")).to_be_visible()
    release.set()

    proposal = row.get_by_role("status", name="refine proposal")
    expect(proposal).to_contain_text("forest-green cloak", timeout=15000)
    proposal.get_by_role("button", name="use this", exact=True).click()
    expect(row.locator(".ptext")).to_have_text("a sprite variation 1, forest-green cloak")


def test_a_round_cut_off_by_a_stopped_server_is_offered_to_resume_and_finishes(
    bare_workbench, page, tmp_path
):
    wb = bare_workbench
    _, entry = post_json(wb.base, "/projects/add", {"path": str(wb.project)})
    post_json(wb.base, "/projects/open", {"id": entry["id"]})
    seed_prompts(wb)
    _, made = post_json(wb.base, "/generate/queue", {"workflow": "flux.json"})
    choose_pipeline(wb)
    # As the last server left it: the round rendered, then stopped while describing.
    cut = {
        "id": "rf-cut",
        "label": "V1",
        "slot": 0,
        "step": "describe",
        "rounds": [],
        "made": 0,
        "form": {
            "target": "a green cloak",
            "keep": [],
            "per": 1,
            "same_seed": True,
            "seed": 3,
            "workflow": "",
            "picture": None,
        },
        "failure": None,
        "auto": None,
        "job_id": "gone",
        "phase": None,
        "reference": None,
        "stored": None,
        "question": None,
        "version": 4,
        "pending": {
            "settings": {
                "prompt": "a sprite variation 1",
                "target": "a green cloak",
                "keep": [],
                "per": 1,
                "seed": 3,
                "workflow": None,
                "rules": "",
                "picture": None,
            },
            "ids": [made["images"][0]["id"]],
            "seen": [],
            "at": "describe",
        },
    }
    (wb.project / ".asset-workbench" / "refine.json").write_text(
        json.dumps([cut]), encoding="utf-8"
    )
    # Opened again, as a restarted server would open it.
    post_json(wb.base, "/projects/remove", {"id": entry["id"]})
    _, entry = post_json(wb.base, "/projects/add", {"path": str(wb.project)})
    post_json(wb.base, "/projects/open", {"id": entry["id"]})
    choose_pipeline(wb)
    wb.fakes.llm = Proposes
    open_stage(page, wb, "prompts")

    row = page.locator(".prow").first
    cut_off = row.get_by_role("status", name="refine interrupted")
    expect(cut_off).to_contain_text("cut off at describing the renders")
    expect(cut_off).to_contain_text("its 1 render is kept")
    cut_off.get_by_role("button", name="resume").click()

    expect(row.get_by_role("status", name="refine proposal")).to_contain_text(
        "forest-green cloak", timeout=15000
    )
