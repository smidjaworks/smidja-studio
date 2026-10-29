"""Every key the page answers goes through the keymap (lib/keymap.js, keys canvas 2026-10-27):
a place declares its scope with `defineKeys` and answers actions with `useKeymap` or `handle`,
so settings can list and rebind them and the hints read them. A hand-written `useKeys` outside
the few layers that only close or step (dialogs, drawers, the viewer shell, a grid's cursor) is
a key settings cannot see."""

from __future__ import annotations

import re
from pathlib import Path

import sprite_workbench
from asset_workbench.web.routes.static import STATIC

SPRITE = Path(sprite_workbench.__file__).parent / "ui" / "static"

# The layers that may call useKeys by hand, and why.
USE_KEYS_ALLOWED = {
    "app:lib/keys.js",  # itself
    "app:lib/keymap.js",  # built on it
    "app:lib/gridcursor.js",  # the arrows and Escape of a grid, then the scope's actions
    "app:ui/dialog.js",  # Escape closes
    "app:ui/drawer.js",  # Escape closes
    "app:ui/key_capture.js",  # the capture of a new key
    "app:shared/confirm.js",  # Enter and Escape of a question
    "app:shared/remove_dialog.js",  # the same
    "app:shared/viewer_shell.js",  # the viewer's fixed keys, then the viewer's own through handle()
    "app:shared/lightbox.js",  # the "gone" notice closes on Escape
    "app:state/progress.js",  # the jobs pill's popover closes on Escape
    "app:stages/generate_palette.js",  # the palette popover closes on Escape
    "app:stages/build/build.js",  # the newer-renders popover closes on Escape
    "app:stages/own_prompts.js",  # Enter adds, Escape closes, inside its own field
    "sprite:keys.js",
    "sprite:keymap.js",
    "sprite:components.js",  # the pick lightbox: arrows, space and Escape, the pick scope's fixed ones
    "sprite:stages/edit/editkeys.js",  # the tool in hand hears a key first, then the edit scope through handle()
}

# Places whose KeyHints must read a scope (a hand list drifts from the keys).
HINTS_WITH_SCOPE = [
    "app:stages/gallery.js",
    "app:panels/library.js",
    "app:panels/frame_sets.js",
    "app:panels/board/board.js",
    "app:panels/level_editor.js",
    "app:stages/gallery_compare.js",
]


def _files():
    for root, tag in ((STATIC, "app"), (SPRITE, "sprite")):
        for path in root.rglob("*.js"):
            if "vendor" in path.parts or "locales" in path.parts:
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
        uses = re.findall(r"<\$\{KeyHints\}[^>]*>", texts[name])
        assert uses, f"{name} draws no KeyHints"
        assert all("scope=" in use for use in uses), f"{name} has a KeyHints without a scope"


def test_every_edit_tool_has_its_shortcut_in_the_tools_scope():
    # The tool's default key lives in stage_keys.js ("tool.<id>"), the tool file only names itself.
    keys = (SPRITE / "stage_keys.js").read_text(encoding="utf-8")
    for path in (SPRITE / "stages" / "edit" / "tools").glob("*.js"):
        for found in re.finditer(r'^  id: "(\w+)",', path.read_text(encoding="utf-8"), re.M):
            assert f'"tool.{found.group(1)}":' in keys, (
                f"{path.name}: tool.{found.group(1)} has no key in stage_keys.js"
            )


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
