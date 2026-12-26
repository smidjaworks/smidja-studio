"""The assets' contact sheet over HTTP (POST /library/export-contact) and where it finds the figures
in the pictures (POST /library/figures): of the assets' own files, as they are now."""

from __future__ import annotations

import base64
import io
import json
import urllib.request

import pytest
from conftest import open_url, post_json, url_of
from PIL import Image, ImageDraw

from gallery.test_picture_edit import keep, open_editor, save_in_editor
from gallery.test_picture_turn import row_of


def _cut(high: int) -> Image.Image:
    """A figure ``high`` rows tall on a see-through canvas, its soles at row 90."""
    image = Image.new("RGBA", (64, 100), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((20, 90 - high, 43, 89), fill=(120, 40, 160, 255))
    return image


def _uncut(workbench) -> str:
    """An asset still on its green; the id it is kept by."""
    out = io.BytesIO()
    Image.new("RGB", (64, 100), (0, 230, 0)).save(out, "PNG")
    file = {"name": "fox.png", "data": base64.b64encode(out.getvalue()).decode()}
    status, answer = post_json(workbench.base, "/assets/import", {"files": [file]})
    assert status == 200, answer
    return answer["files"][0]["id"]


def _found(workbench, ids: list[str]) -> list[dict]:
    status, answer = post_json(workbench.base, "/library/figures", {"ids": ids})
    assert status == 200, answer
    return answer["figures"]


def _manifest(workbench, body: dict) -> dict:
    request = urllib.request.Request(
        url_of(workbench.base, "/library/export-contact"),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with open_url(request) as response, Image.open(io.BytesIO(response.read())) as sheet:
        sheet.load()
        return json.loads(sheet.text["manifest"])


@pytest.mark.parametrize("how", ["new", "replace"])
def test_a_picture_cut_out_in_the_app_stands_at_one_scale_as_it_is_now(workbench, how):
    fox = _uncut(workbench)
    assert _found(workbench, [fox])[0]["why"] == "uncut"
    opened = open_editor(workbench, fox)
    save_in_editor(workbench, _cut(60))
    status, made = keep(workbench, {"library_id": fox, "set": opened["set"], "keep": how})
    assert status == 200, made
    assert _found(workbench, [made["id"]]) == [
        {"id": made["id"], "head": 30, "soles": 90, "rows": 100, "why": None}
    ]
    body = {"ids": [made["id"]], "layout": "one-scale", "figures": {made["id"]: {"name": "fox"}}}
    (stood,) = _manifest(workbench, body)["images"]
    assert (stood["name"], stood["head"], stood["soles"], stood["tall"]) == ("fox", 30, 90, 100.0)


def test_a_grid_says_what_the_assets_say_and_a_refusal_has_its_code(workbench):
    fox = _uncut(workbench)
    manifest = _manifest(workbench, {"ids": [fox], "columns": 2, "tile": 128})
    row = row_of(workbench, fox)
    assert manifest["settings"] == {"columns": 2, "tile": 128, "caption": "prompt"}
    assert [(one["prompt"], one["seed"]) for one in manifest["images"]] == [
        (row["prompt"] or None, row["seed"])
    ]
    for body, code in (
        ({"ids": [fox], "layout": "one-scale"}, "export.sheet_uncut"),
        ({"ids": [fox], "layout": "one-scale", "against": "x"}, "export.sheet_against"),
        ({"ids": [fox], "columns": 40}, "export.sheet_settings"),
        ({"ids": ["nobody"]}, "library.missing"),
    ):
        status, refused = post_json(workbench.base, "/library/export-contact", body)
        assert status in (400, 404) and refused["code"] == code
