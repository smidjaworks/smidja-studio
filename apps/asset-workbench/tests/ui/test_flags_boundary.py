"""Components never know about feature flags (settings › features; docs/spec/sections/shell.md).

An entry of a registry is tagged `feature: "<id>"` in data, and the flags are applied once,
where a registry is read: lib/flags.ts (`withFeatures`, `enabledOnly`) is imported only by the
registries' accessors and state/flags.tsx, and state/flags.tsx only by app.tsx, which waits for
the answer and mounts the provider, and by settings › features, which edits the switches. A
component that wants to hide something tags its registry entry instead of asking a flag.
"""

from __future__ import annotations

import posixpath
import re

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules

IMPORT = re.compile(
    r'import\s+(?:type\s+)?(?:\{([^}]*)\}|[^"\';]*?)\s*from\s*["\'](\.{1,2}/[^"\']+)["\']',
    re.S,
)

# Who may import the flags themselves: the registries' accessors, and the provider.
LIB_FLAGS = "lib/flags.js"
MAY_IMPORT_LIB_FLAGS = {
    "lib/route.ts",  # the places, their paths and the router's tables
    "lib/commands.ts",  # what the ctrl+K palette is offered
    "lib/keymaps.ts",  # the key and knob scopes settings lists
    "lib/sound_sides.ts",  # the sides the sound place has
    "panels/board/chat_entry.ts",  # the board's chat, as its head and the empty board offer it
    "panels/board/chat_reach.ts",  # what a board chat line may reach besides the board
    "state/flags.tsx",  # takes the server's answer in
}
# Who may reach the provider, and for what.
STATE_FLAGS = "state/flags.js"
MAY_IMPORT_STATE_FLAGS = {
    "app.tsx": {"FlagsProvider", "loadFlags"},  # waits for the answer and mounts the provider
    "panels/features_section.tsx": {"useFlags"},  # settings › features, which edits them
}


def imports() -> dict[str, list[tuple[str, set[str]]]]:
    """Each module's relative imports: the target (as its `.js` URL) and the names it takes."""
    found = {}
    for file in page_modules():
        name = file.relative_to(STATIC).as_posix()
        text = file.read_text(encoding="utf-8")
        found[name] = [
            (
                posixpath.normpath(posixpath.join(posixpath.dirname(name), target)),
                {n.strip().split(" as ")[0] for n in (names or "").split(",") if n.strip()},
            )
            for names, target in IMPORT.findall(text)
        ]
    return found


def test_only_the_registries_accessors_read_the_flags():
    reading = {name for name, targets in imports().items() for t, _ in targets if t == LIB_FLAGS}
    assert reading - MAY_IMPORT_LIB_FLAGS == set()
    assert {"lib/route.ts", "state/flags.tsx"} <= reading


def test_only_the_shell_and_the_settings_section_reach_the_provider():
    wrong = [
        f"{name} imports {sorted(names)} from {STATE_FLAGS}"
        for name, targets in imports().items()
        for target, names in targets
        if target == STATE_FLAGS and not names <= MAY_IMPORT_STATE_FLAGS.get(name, set())
    ]
    assert wrong == []


def test_the_flags_module_is_where_the_test_looks():
    assert (STATIC / "lib/flags.ts").is_file() and (STATIC / "state/flags.tsx").is_file()
