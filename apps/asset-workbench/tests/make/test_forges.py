"""Forges (docs/spec/sections/prompts.md#forges): the built-in ones listed, a forge file checked,
imported, written for and removed; a file that is no forge refused in prompt-forge's codes."""

from __future__ import annotations

import base64

from conftest import FakeCompleter, get_json, post_json

FLUX = """+++
id = "flux"
name = "FLUX.1"
description = "one paragraph per prompt"
kind = "image"
+++
# FLUX.1 output contract

FLUX-RULES-MARKER: write one paragraph.
"""


def upload(text: str | bytes, name: str = "flux.md") -> dict:
    data = text.encode("utf-8") if isinstance(text, str) else text
    return {"name": name, "data": base64.b64encode(data).decode("ascii")}


def forges(base) -> list[tuple[str, bool]]:
    return [(f["id"], f["imported"]) for f in get_json(base, "/forges.json")["forges"]]


def test_the_built_in_forges_are_listed(workbench):
    listed = get_json(workbench.base, "/forges.json")["forges"]

    assert [(f["id"], f["kind"], f["imported"]) for f in listed] == [
        ("qwen", "image", False),
        ("h3", "video", False),
        ("music", "song", False),
    ]


def test_a_forge_file_is_checked_then_imported_and_listed(workbench):
    status, preview = post_json(workbench.base, "/forges/check", upload(FLUX))
    assert status == 200, preview
    assert (preview["id"], preview["name"], preview["kind"]) == ("flux", "FLUX.1", "image")
    assert "FLUX-RULES-MARKER" in preview["contract"]
    assert ("flux", True) not in forges(workbench.base)  # a check keeps nothing

    status, kept = post_json(workbench.base, "/forges/import", upload(FLUX))
    assert status == 200, kept
    assert kept == {
        "id": "flux",
        "name": "FLUX.1",
        "description": "one paragraph per prompt",
        "kind": "image",
        "imported": True,
    }
    assert forges(workbench.base)[-1] == ("flux", True)
    assert (workbench.home / "forges" / "flux.md").read_text(encoding="utf-8") == FLUX


def test_an_id_a_forge_has_is_refused(workbench):
    post_json(workbench.base, "/forges/import", upload(FLUX))

    again = post_json(workbench.base, "/forges/import", upload(FLUX, "flux-2.md"))
    builtin = post_json(workbench.base, "/forges/check", upload(FLUX.replace('"flux"', '"qwen"')))

    assert again[0] == 400 and again[1]["code"] == "forge.duplicate"
    assert builtin[0] == 400 and builtin[1]["code"] == "forge.duplicate"


def test_a_file_that_is_no_forge_is_refused_with_why(workbench):
    skill = "---\nname: a-skill\ndescription: a skill\n---\n# A skill\n"
    cases = [
        (upload(skill, "SKILL.md"), "forge.no_front_matter"),
        (upload(FLUX.replace('kind = "image"', 'kind = "3d"')), "forge.unknown_kind"),
        (upload(FLUX.replace('name = "FLUX.1"\n', "")), "forge.missing_field"),
        (upload(FLUX, "flux.txt"), "forge.import_not_markdown"),
        (upload(FLUX + "x" * 33_000), "forge.too_large"),
        ({"name": "flux.md", "data": ""}, "forge.import_unreadable"),
    ]
    for body, code in cases:
        status, refused = post_json(workbench.base, "/forges/import", body)
        assert (status, refused["code"]) == (400, code), (code, refused)
    assert all(not imported for _, imported in forges(workbench.base))


def test_the_writer_writes_for_an_imported_forge_with_its_own_rules(workbench):
    seen = []

    class Recording(FakeCompleter):
        def complete(self, messages):
            seen.append(messages)
            return super().complete(messages)

    workbench.fakes.llm = Recording
    post_json(workbench.base, "/forges/import", upload(FLUX))
    status, saved = post_json(workbench.base, "/settings", {"target_model": "flux"})
    assert status == 200, saved

    status, written = post_json(workbench.base, "/prompts/generate", {"anchor": "a deer"})

    assert status == 200, written
    system = seen[-1][0]["content"]
    assert "prompt engineer for FLUX.1" in system and "FLUX-RULES-MARKER" in system
    assert system.rindex("FLUX-RULES-MARKER") < system.rindex("Return ONLY a single JSON object")


def test_a_target_that_is_no_forge_is_refused(workbench):
    status, refused = post_json(workbench.base, "/settings", {"target_model": "flux"})
    assert (status, refused["code"]) == (400, "settings.target_unknown")

    status, refused = post_json(
        workbench.base, "/prompts/generate", {"anchor": "a deer", "target_model": "flux"}
    )
    assert (status, refused["code"]) == (400, "forge.unknown")


def test_an_imported_forge_is_removed_and_the_setting_falls_back(workbench):
    post_json(workbench.base, "/forges/import", upload(FLUX))
    post_json(workbench.base, "/settings", {"target_model": "flux"})

    status, removed = post_json(workbench.base, "/forges/flux", None, method="DELETE")

    assert (status, removed) == (200, {"removed": "flux"})
    assert ("flux", True) not in forges(workbench.base)
    assert get_json(workbench.base, "/settings.json")["target_model"] == "qwen"


def test_a_built_in_forge_or_one_not_there_is_not_removed(workbench):
    builtin = post_json(workbench.base, "/forges/qwen", None, method="DELETE")
    missing = post_json(workbench.base, "/forges/flux", None, method="DELETE")

    assert (builtin[0], builtin[1]["code"]) == (400, "forge.builtin")
    assert (missing[0], missing[1]["code"]) == (404, "forge.missing")
    assert ("qwen", False) in forges(workbench.base)


def test_a_broken_file_in_the_folder_is_skipped(workbench):
    folder = workbench.home / "forges"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "broken.md").write_text("# not a forge\n", encoding="utf-8")

    assert [f for f, _ in forges(workbench.base)] == ["qwen", "h3", "music"]
