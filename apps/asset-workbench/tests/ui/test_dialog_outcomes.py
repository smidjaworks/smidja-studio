"""A dialog foot's outcome is a short lowercase fragment of what the commit leaves behind
(docs/design/patterns.md, Dialogs; ui/dialog_foot.tsx): no capital to start, no period to end.

Read from the source: every `outcome={t("…")` or `outcome={tn(n, "…", "…")` written as a literal.
An outcome made by a function (a set's, a sync's) is for the reviewer."""

from __future__ import annotations

import re

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules

_OUTCOME = re.compile(r'outcome=\{tn?\((?:[^,"]+,\s*)?"([^"]*)"(?:,\s*"([^"]*)")?')


def _bad(words: str) -> bool:
    return bool(words) and (words[0].isupper() or words.rstrip().endswith("."))


def test_an_outcome_starts_lowercase_and_ends_without_a_period():
    bad = []
    for path in page_modules():
        text = path.read_text(encoding="utf-8")
        for match in _OUTCOME.finditer(text):
            said = [words for words in match.groups() if words]
            if any(_bad(words) for words in said):
                bad.append(f"{path.relative_to(STATIC).as_posix()}: {said[0]!r}")
    assert not bad, "an outcome that reads as a sentence:\n" + "\n".join(bad)
