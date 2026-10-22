"""The compose endpoints: the layers kept, the plan, a layer's frames and the save."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from sprite_workbench import Workbench, create_app

from test_compose import Sets, anchored, sheet_of


@pytest.fixture()
def site(tmp_path):
    base = sheet_of(tmp_path / "walk", 4)
    anchored(base, {n: [18, 20] for n in range(4)})
    sword = sheet_of(tmp_path / "sword", 3, size=(6, 20), colour=(180, 190, 210, 255))
    workbench = Workbench(base, output_root=tmp_path / "out")
    with TestClient(create_app(workbench, layers=Sets(sword=sword))) as client:
        yield client, tmp_path / "out"


def test_layers_are_kept_and_planned(site):
    client, out = site
    state = client.get("/compose/state.json").json()
    assert state["sets"] == [{"name": "sword", "count": 3, "points": []}]
    assert state["base"]["points"] == ["hand"] and state["document"]["layers"] == []

    layer = {"id": "sword", "set": "sword", "to": "hand", "frames": {"f_1": {"dx": 2}}}
    kept = client.put("/compose/layers", json={"layers": [layer]})
    assert kept.status_code == 200
    assert kept.json()["plan"]["layers"]["sword"][1]["keyed"] is True
    assert json.loads((out / "compose" / "walk.json").read_text())["layers"][0]["id"] == "sword"

    planned = client.post("/compose/plan", json={"fps": 10}).json()
    assert planned["animate"]["count"] == 4 and planned["layout"]["length"] == 4


def test_a_bad_layer_is_refused_in_words(site):
    client, _ = site
    refused = client.put("/compose/layers", json={"layers": [{"id": "x", "set": "axe", "to": "hand"}]})
    assert refused.status_code == 400
    assert "no frame set" in refused.json()["error"]


def test_a_layer_frame_is_served_and_an_unknown_set_is_not(site):
    client, _ = site
    got = client.get("/compose/layer/sword/1")
    assert got.status_code == 200 and got.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(got.content)).size == (6, 20)
    assert client.get("/compose/layer/sword/9").status_code == 404
    assert client.get("/compose/layer/axe/0").status_code == 404


def test_save_writes_the_animation_and_the_layers_file_and_refuses_to_overwrite(site):
    client, out = site
    layer = {"id": "sword", "set": "sword", "to": "hand"}
    client.put("/compose/layers", json={"layers": [layer]})
    saved = client.post("/compose/save", json={"format": "gif"})
    assert saved.status_code == 200, saved.text
    assert (out / "anims" / "walk-compose.gif").is_file()
    assert Path(saved.json()["layers_file"]).name == "walk-compose.layers.json"
    again = client.post("/compose/save", json={"format": "gif"})
    assert again.status_code == 409


def test_pictures_are_imported_one_by_one_and_served_as_a_set(site):
    client, _ = site
    out = BytesIO()
    Image.new("RGBA", (10, 14), (255, 0, 0, 255)).save(out, format="PNG")
    assert client.post("/compose/images/axe", content=out.getvalue()).json() == {"set": "image:axe", "count": 1}
    assert {"name": "image:axe", "count": 1, "points": []} in client.get("/compose/state.json").json()["sets"]
    got = client.get("/compose/layer/image:axe/0")
    assert got.status_code == 200 and Image.open(BytesIO(got.content)).size == (10, 14)
    bad = client.post("/compose/images/axe", content=b"nope")
    assert bad.status_code == 400
