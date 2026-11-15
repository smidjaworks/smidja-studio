"""Recolour a picture from where it is shown (make from canvas 2026-11-15, 5A): "recolour…" in
the make list opens the picture big beside the colour work edit's colours tab does; a moved group
shows on the picture only, and "keep the recolour" makes a new picture beside the old one. From a
board it is put next to the picture it was made from, the two related."""

from __future__ import annotations

import base64
import io

from conftest import get_json, post_json, put_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets

SIDE = 16
RED, DARK_RED, BLUE = (200, 40, 44), (120, 24, 28), (40, 70, 170)
AT_RED, AT_BLUE = (2, 3), (3, 9)


def robed() -> Image.Image:
    """A red robe in two shades over a blue band, on a see-through ground."""
    image = Image.new("RGBA", (SIDE, SIDE), (0, 0, 0, 0))
    for x in range(2, 14):
        for y in range(2, 8):
            image.putpixel((x, y), (*(RED if x % 3 else DARK_RED), 255))
        for y in range(8, 12):
            image.putpixel((x, y), (*BLUE, 255))
    return image


def as_upload(image: Image.Image, name: str = "fox.png") -> dict:
    out = io.BytesIO()
    image.save(out, "PNG")
    return {"name": name, "data": base64.b64encode(out.getvalue()).decode()}


def shown(dialog, which: str, at: tuple[int, int]) -> list[int]:
    """One pixel of the picture as the dialog shows it (`which`: after or before)."""
    return dialog.locator(f'.rcp-canvas[data-shown="{which}"]').evaluate(
        "(canvas, at) => Array.from(canvas.getContext('2d').getImageData(at[0], at[1], 1, 1).data)",
        list(at),
    )


def turn_the_robe_green(dialog) -> None:
    red = dialog.locator(".colour-row").first  # the robe has the most pixels
    expect(red.locator(".colour-name")).to_have_text("red")
    red.locator(".colour-pick").click()
    dialog.get_by_label("hue", exact=True).evaluate(
        "(input) => { input.value = '120'; input.dispatchEvent(new Event('input', { bubbles: true })); }"
    )
    expect(red.locator(".colour-after")).to_be_visible()
    dialog.page.mouse.move(0, 0)  # off the row, which lights its group while hovered


def is_green(pixel: list[int]) -> bool:
    r, g, b, a = pixel
    return a == 255 and g > r and g > b


def entries(workbench) -> list[dict]:
    return get_json(workbench.base, "/library.json")["entries"]


def test_recolour_on_an_assets_picture_keeps_a_new_picture_beside_it(workbench, page):
    status, answer = post_json(
        workbench.base, "/assets/import", {"files": [as_upload(robed())], "tags": ["fox"]}
    )
    assert status == 200, answer
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(1)
    page.locator(".gallery-tile").first.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="recolour…").click()

    dialog = page.get_by_role("dialog", name="recolour a picture")
    expect(dialog).to_contain_text("16×16")
    keep = dialog.get_by_role("button", name="keep the recolour")
    # The groups are found as it opens; nothing is moved yet, so there is nothing to keep.
    expect(dialog.locator(".colour-row").nth(1).locator(".colour-name")).to_have_text("blue")
    expect(keep).to_be_disabled()
    assert shown(dialog, "after", AT_RED) == [*RED, 255]

    turn_the_robe_green(dialog)
    eventually(lambda: is_green(shown(dialog, "after", AT_RED)))
    assert shown(dialog, "after", AT_BLUE) == [*BLUE, 255]
    # Side by side: the picture as it is stays beside the look.
    dialog.get_by_role("group", name="the picture shown").get_by_role(
        "button", name="side by side"
    ).click()
    expect(dialog.locator(".rcp-canvas")).to_have_count(2)
    # The second canvas is painted a frame after it is laid out.
    eventually(lambda: shown(dialog, "before", AT_RED) == [*RED, 255])

    # The look kept by name is offered for this picture.
    dialog.get_by_label("look name").fill("forest")
    with page.expect_response("**/recolour/picture/looks") as look:
        dialog.get_by_role("button", name="keep as a look").click()
    assert look.value.status == 200
    expect(dialog.locator(".look-chip")).to_have_text("forest")

    with page.expect_response("**/recolour/picture") as made:
        keep.click()
    assert made.value.status == 200
    expect(dialog).to_have_count(0)
    expect(page.locator(".toast", has_text="in assets")).to_be_visible()
    # The place reads again: the new picture is beside the old one, which is as it was.
    expect(page.locator(".gallery-tile")).to_have_count(2)
    kept = entries(workbench)
    assert len(kept) == 2
    new = next(entry for entry in kept if entry["id"] == made.value.json()["picture"]["id"])
    assert "recolour" in new["tags"] and "fox" in new["tags"]


def test_recolour_from_a_board_puts_the_new_picture_beside_the_old_one_related(workbench, page):
    _, fox = post_json(workbench.base, "/board/picture", {"upload": as_upload(robed())})
    item = {"id": "fox", "kind": "picture", "x": 40, "y": 40, "w": 160, "h": 160}
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{**item, "source": fox["source"], "name": "Fox Girl"}], "edges": []},
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(workbench.base + "/#/board")

    page.locator('[data-id="fox"]').click(button="right")
    page.get_by_role("menuitem", name="recolour…").click()
    dialog = page.get_by_role("dialog", name="recolour a picture")
    expect(dialog).to_contain_text("recolour Fox Girl")
    turn_the_robe_green(dialog)
    with page.expect_response("**/recolour/picture") as made:
        dialog.get_by_role("button", name="keep the recolour").click()
    assert made.value.status == 200
    expect(dialog).to_have_count(0)

    # The board's own picture was kept in assets on the way, the recolour beside it.
    assert len(entries(workbench)) == 2
    expect(
        page.locator(".board-item.picture, [data-id]").filter(has=page.locator("img"))
    ).to_have_count(2)

    def related() -> bool:
        board = get_json(workbench.base, "/board/board.json")
        edges = board["edges"]
        return (
            len(board["items"]) == 2
            and len(edges) == 1
            and edges[0]["to"] == "fox"
            and edges[0]["label"] == "recolour of"
        )

    eventually(related)
    new = next(
        it for it in get_json(workbench.base, "/board/board.json")["items"] if it["id"] != "fox"
    )
    assert new["x"] >= 40 + 160  # to the right of the one it was made from
