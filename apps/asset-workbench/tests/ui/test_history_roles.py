"""Every role the server records on a history link has its words both ways on the page
(shared/history_model.ts, ROLES): without a row, "made from this" reads "edited from of 1 still"."""

from __future__ import annotations

import re
from pathlib import Path

import asset_workbench
import sprite_workbench
from asset_workbench.features.core.routes.static import STATIC

SOURCES = [Path(package.__file__).parent for package in (asset_workbench, sprite_workbench)]

# Where a link's role is written: `"role": "…"`, `role="…"`, a module's ROLE or ROLES. A role is
# words, so one with no space in it (a chat message's "user") is another kind.
_WRITTEN = re.compile(r"""\brole"?\s*[:=]\s*"([a-z]+(?: [a-z]+)+)\"""")
_NAMED = re.compile(r"^ROLES?\b[^=\n]*= (.+)$", re.M)
_WORDS = re.compile(r'"([a-z]+(?: [a-z]+)+)"')


def _recorded() -> set[str]:
    # A render made again from another: a pair of its id and the role (generate_stage.py).
    found = {"more like"}
    for root in SOURCES:
        for path in root.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            found |= set(_WRITTEN.findall(text))
            for named in _NAMED.findall(text):
                found |= set(_WORDS.findall(named))
    return found


def test_every_role_the_server_records_reads_both_ways():
    page = (STATIC / "shared" / "history_model.ts").read_text(encoding="utf-8")
    table = page[page.index("const ROLES") : page.index("const backward")]
    said = set(
        re.findall(r'^  "([^"]+)": \{ back: w\("[^"]+"\), forward: w\("[^"]+"\) \}', table, re.M)
    )

    recorded = _recorded()

    assert {"edited from", "cleaned from", "before the edit", "packed from"} <= recorded
    assert sorted(recorded - said) == []
