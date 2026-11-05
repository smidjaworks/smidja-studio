"""The component catalogue lists every icon ui/icons.tsx has, so a page author finds it there."""

from __future__ import annotations

import re
from pathlib import Path

from asset_workbench.features.core.routes.static import STATIC

CATALOG = Path(__file__).resolve().parents[4] / "docs" / "spec" / "component-catalog.md"


def test_the_catalogue_names_every_icon():
    icons = re.findall(
        r"^export function Icon(\w+)\(", (STATIC / "ui/icons.tsx").read_text(encoding="utf-8"), re.M
    )
    listed = (
        CATALOG.read_text(encoding="utf-8").split("Icons available:", 1)[1].split("(`tests/", 1)[0]
    )
    named = set(re.findall(r"\w+", listed))
    assert icons and [icon for icon in icons if icon not in named] == []
