from __future__ import annotations
import json
from conftest import FakeCompleter, post_json

OUT = r"C:/Users/ppincak/AppData/Local/Temp/claude/J--programming-projects-games-scripts-asset-workbench/4ce347da-9436-41f7-8cae-ceb6abe9c972/scratchpad/shots"

class _TwoLooks(FakeCompleter):
    def complete(self, messages):
        return json.dumps({"groups": [
            {"pictures": [1, 3, 4], "summary": "red dress, eyes open"},
            {"pictures": [2], "summary": "eyes closed, no ornament"},
        ]})

def test_shots(workbench, page):
    page.set_viewport_size({"width": 1440, "height": 900})
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 40})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    page.goto(f"{workbench.base}/?stage=gallery")
    page.wait_for_selector(".gallery-tile")
    page.screenshot(path=OUT + "/grid.png")
    page.get_by_role("group", name="layout").get_by_role("button", name="by look").click()
    page.wait_for_timeout(500)
    page.screenshot(path=OUT + "/look_empty_disabled.png")
    for k in range(5):
        page.locator(".gallery-tile").nth(k).get_by_role("button", name="select for bulk marks").click()
    page.wait_for_timeout(300)
    page.screenshot(path=OUT + "/look_with_selection.png")
