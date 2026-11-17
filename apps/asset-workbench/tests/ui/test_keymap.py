"""Every key the page answers goes through the keymap (lib/keymap.ts, keys canvas 2026-10-27):
a place declares its scope with `defineKeys` and answers actions with `useKeymap` or `handle`,
so settings can list and rebind them and the hints read them. A hand-written `useKeys` outside
the few layers that only close or step (dialogs, drawers, the viewer shell, a grid's cursor) is
a key settings cannot see."""

from __future__ import annotations

import re

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules

# The layers that may call useKeys by hand, and why.
USE_KEYS_ALLOWED = {
    "app:lib/keys.ts",  # itself
    "app:lib/keymap.ts",  # built on it
    "app:lib/gridcursor.ts",  # the arrows and Escape of a grid, then the scope's actions
    "app:ui/dialog.tsx",  # Escape closes
    "app:ui/drawer.tsx",  # Escape closes
    "app:ui/key_capture.tsx",  # the capture of a new key
    "app:shared/confirm.tsx",  # Enter and Escape of a question
    "app:panels/settings/settings.tsx",  # over its Dialog, heard while typing: the palette's key, then its scope through handle()
    "app:shared/remove_dialog.tsx",  # the same
    "app:shared/viewer_shell.tsx",  # the viewer's fixed keys, then the viewer's own through handle()
    "app:shared/lightbox.tsx",  # the "gone" notice closes on Escape
    "app:state/jobs_pill.tsx",  # the jobs pill's popover closes on Escape
    "app:stages/generate_palette.tsx",  # the palette popover closes on Escape
    "app:stages/build/build_setbar.tsx",  # the newer-renders popover closes on Escape
    "app:stages/build/frame_lightbox.tsx",  # the pick lightbox: arrows, space and Escape, the pick scope's fixed ones
    "app:stages/build/edit/editkeys.ts",  # the tool in hand hears a key first, then the edit scope through handle()
}

# Places whose KeyHints must read a scope (a hand list drifts from the keys).
HINTS_WITH_SCOPE = [
    "app:stages/assets/assets.tsx",
    "app:stages/assets/frame_sets.tsx",
    "app:panels/board/board_parts.tsx",
    "app:panels/level/editor_parts.tsx",
    "app:shared/compare_view.tsx",
    "app:stages/assets_review.tsx",
    "app:stages/prompts/table.tsx",
]


def _files():
    for root, tag in ((STATIC, "app"),):
        for path in page_modules(root):
            if "locales" in path.parts:
                continue
            yield f"{tag}:{path.relative_to(root).as_posix()}", path.read_text(encoding="utf-8")


def test_every_key_handler_outside_the_allowed_layers_goes_through_the_keymap():
    stray = [
        name
        for name, text in _files()
        if re.search(r"\buseKeys\(", text) and name not in USE_KEYS_ALLOWED
    ]
    assert not stray, (
        "useKeys by hand (declare the scope with defineKeys and use useKeymap or handle):\n"
        + "\n".join(stray)
    )


def test_the_hints_of_a_place_read_its_scope():
    texts = dict(_files())
    for name in HINTS_WITH_SCOPE:
        uses = re.findall(r"<(?:\$\{KeyHints\}|KeyHints\b)[^>]*>", texts[name])
        assert uses, f"{name} draws no KeyHints"
        assert all("scope=" in use for use in uses), f"{name} has a KeyHints without a scope"


def test_every_edit_tool_has_its_shortcut_in_the_tools_scope():
    # The tool's default key lives in stage_keys.ts ("tool.<id>"), the tool file only names itself.
    keys = (STATIC / "stages" / "build" / "stage_keys.ts").read_text(encoding="utf-8")
    tools = STATIC / "stages" / "build" / "edit" / "tools"
    ids = [
        (path.name, found.group(1))
        for path in sorted(tools.glob("*.ts*"))
        for found in re.finditer(r'^  id: "(\w+)",', path.read_text(encoding="utf-8"), re.M)
    ]
    assert ids, "no edit tool found: the glob no longer matches the tools' files"
    for name, tool in ids:
        assert f'"tool.{tool}":' in keys, f"{name}: tool.{tool} has no key in stage_keys.ts"


def test_a_declared_action_has_keys_and_a_label():
    # defineKeys("scope", { id: { keys: [...], label: ... } }): every entry names both.
    entry = re.compile(r"^\s{2}(\w+): \{ (.*?) \},?$", re.M)
    for name, text in _files():
        for block in re.finditer(
            r"defineKeys\(\"[\w.]+\", (?:gridActions\()?\{(.*?)\n\}\)", text, re.S
        ):
            for found in entry.finditer(block.group(1)):
                body = found.group(2)
                assert "keys: [" in body and "label:" in body, (
                    f"{name}: {found.group(1)} lacks keys or a label"
                )
