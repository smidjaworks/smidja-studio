"""What the page is told of the server's system, with no game open."""

from __future__ import annotations

from conftest import get_json

from asset_workbench import platforms
from workbench_fs import current


def test_the_page_is_told_how_paths_compare_and_what_a_program_is_called(bare_workbench):
    answer = get_json(bare_workbench.base, "/system.json")
    assert answer == {
        "folds_case": current().fold("A") == current().fold("a"),
        "program_endings": list(platforms.current().programs.endings),
    }
