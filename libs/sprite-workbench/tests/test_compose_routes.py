"""The compose endpoints: the layers kept, the plan and a layer's frames."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_compose import Sets, anchored, sheet_of

from sprite_workbench import Workbench, compose, create_app


@pytest.fixture()
def site(tmp_path):
    base = sheet_of(tmp_path / "walk", 4)
    anchored(base, {n: [18, 20] for n in range(4)})
    sword = sheet_of(tmp_path / "sword", 3, size=(6, 20), colour=(180, 190, 210, 255))
    workbench = packed(Workbench(base, output_root=tmp_path / "out"))
    workbench.animate.store("walk", {"fps": 10})
    with TestClient(create_app(workbench, layers=Sets(sword=sword))) as client:
        yield client, tmp_path / "out"


def packed(workbench: Workbench) -> Workbench:
    """The workbench with its set's sheet saved, which compose is made on."""
    workbench.pack.save({"columns": 2}, workbench.sheet_output())
    workbench.note_saved_sheet()
    return workbench


def test_layers_are_kept_and_planned(site):
    client, out = site
    state = client.get("/compose/state.json").json()
    assert [(s["name"], s["kind"]) for s in state["sets"]] == [
        ("anim:walk", "animation"),
        ("sword", "set"),
    ]
    assert state["sets"][1] == {"name": "sword", "count": 3, "points": [], "kind": "set"}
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
    refused = client.put(
        "/compose/layers", json={"layers": [{"id": "x", "set": "axe", "to": "hand"}]}
    )
    assert refused.status_code == 400
    assert "no frame set" in refused.json()["message"]


def test_a_layer_frame_is_served_and_an_unknown_set_is_not(site):
    client, _ = site
    got = client.get("/compose/layer/sword/1")
    assert got.status_code == 200 and got.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(got.content)).size == (6, 20)
    assert client.get("/compose/layer/sword/9").status_code == 404
    assert client.get("/compose/layer/axe/0").status_code == 404


def test_pictures_are_imported_one_by_one_and_served_as_a_set(site):
    client, _ = site
    out = BytesIO()
    Image.new("RGBA", (10, 14), (255, 0, 0, 255)).save(out, format="PNG")
    assert client.post("/compose/images/axe", content=out.getvalue()).json() == {
        "set": "image:axe",
        "count": 1,
    }
    assert {"name": "image:axe", "count": 1, "points": [], "kind": "pictures"} in client.get(
        "/compose/state.json"
    ).json()["sets"]
    got = client.get("/compose/layer/image:axe/0")
    assert got.status_code == 200 and Image.open(BytesIO(got.content)).size == (10, 14)
    bad = client.post("/compose/images/axe", content=b"nope")
    assert bad.status_code == 400


def test_without_a_saved_sheet_compose_says_so_and_refuses_the_rest(tmp_path):
    base = sheet_of(tmp_path / "walk", 2)
    with TestClient(
        create_app(Workbench(base, output_root=tmp_path / "out"), layers=Sets())
    ) as client:
        assert client.get("/compose/state.json").json()["sheet"] is None
        assert client.post("/compose/plan", json={}).status_code == 409
        assert client.put("/compose/layers", json={"layers": []}).status_code == 409


def test_the_base_is_a_sheet_animation_played_in_its_order_at_its_own_timing(site):
    client, out = site
    workbench = client.app.state.workbench
    workbench.animate.store("back", {"frames": [3, 2, 2], "durations": "100,200,300"})
    state = client.get("/compose/state.json").json()
    assert state["base"]["animation"] == "walk"
    assert [a["name"] for a in state["base"]["animations"]] == ["walk", "back"]

    layer = {"id": "sword", "set": "sword", "to": "hand", "frames": {"f_2": {"dx": 4}}}
    chosen = client.put("/compose/layers", json={"layers": [layer], "base": "back"}).json()
    assert chosen["base"]["stems"] == ["f_3", "f_2", "f_2"] and chosen["base"]["durations"] == [
        100,
        200,
        300,
    ]
    assert chosen["document"]["base"] == "back"
    # A layer change that leaves the base out keeps the one chosen.
    assert (
        client.put("/compose/layers", json={"layers": [layer]}).json()["base"]["animation"]
        == "back"
    )
    assert client.get("/compose/base/0").content == (out.parent / "walk" / "f_3.png").read_bytes()

    planned = client.post("/compose/plan", json={"fps": 50, "reverse": True}).json()
    assert planned["animate"]["durations"] == [100, 200, 300]
    assert planned["animate"]["order"] == [0, 1, 2]
    # A hold is compose's own: it stretches the scene, the sheet's animation stays as it was.
    held = client.put(
        "/compose/layers", json={"layers": [layer], "base": "back", "holds": {"1": 600}}
    ).json()
    assert held["document"]["holds"] == {"1": 600} and held["base"]["durations"] == [100, 200, 300]
    assert client.post("/compose/plan", json={}).json()["animate"]["durations"] == [100, 600, 300]
    # Left out, the holds stay; an empty object lets them go.
    assert client.put("/compose/layers", json={"layers": [layer]}).json()["document"]["holds"] == {
        "1": 600
    }
    assert (
        "holds"
        not in client.put("/compose/layers", json={"layers": [layer], "holds": {}}).json()[
            "document"
        ]
    )
    # A key on a frame the new base does not play is kept, for when it is chosen again.
    walk = client.put(
        "/compose/layers",
        json={"layers": [{**layer, "frames": {"f_0": {"dy": 1}}}], "base": "walk"},
    )
    assert walk.status_code == 200
    refused = client.put("/compose/layers", json={"layers": [], "base": "jump"})
    assert refused.status_code == 400 and "jump" in refused.json()["message"]


def test_another_sets_sheet_animation_is_a_layer_that_keeps_its_timing(tmp_path):
    base = sheet_of(tmp_path / "walk", 4)
    anchored(base, {n: [18, 20] for n in range(4)})
    sword = sheet_of(tmp_path / "sword", 3, size=(6, 20), colour=(180, 190, 210, 255))
    workbench = packed(Workbench(base, output_root=tmp_path / "out"))
    workbench.animate.store("walk", {"durations": "100,100,100,100"})
    swinging = packed(Workbench(sword, output_root=tmp_path / "out"))
    swinging.animate.store("swing", {"frames": [2, 1], "durations": "50,150"})
    sets = Sets(sword=sword)
    sets.sheets = {"sword": swinging.sheet_output()}
    with TestClient(create_app(workbench, layers=sets)) as client:
        listed = {s["name"]: s for s in client.get("/compose/state.json").json()["sets"]}
        swing = listed["anim:sword:swing"]
        assert (swing["kind"], swing["sheet"], swing["animation"], swing["count"], swing["ms"]) == (
            "animation",
            "sword",
            "swing",
            2,
            200,
        )
        assert (
            client.get("/compose/layer/anim:sword:swing/0").content
            == (sword / "f_2.png").read_bytes()
        )

        layer = {"id": "blade", "set": "anim:sword:swing", "to": "hand", "mode": "time"}
        plan = client.put("/compose/layers", json={"layers": [layer]}).json()["plan"]
        # Base frames start at 0, 100, 200, 300ms; the swing is on frame 0 for 50ms, then 1 for 150.
        assert [row["child"] for row in plan["layers"]["blade"]] == [0, 1, 0, 1]


LAYER = {"id": "sword", "set": "sword", "to": "hand"}


@pytest.fixture()
def renders(monkeypatch):
    """How often the composition was drawn."""
    drawn = []
    real = compose.render

    def counted(*args, **knobs):
        drawn.append(1)
        return real(*args, **knobs)

    monkeypatch.setattr(compose, "render", counted)
    return drawn


def test_the_same_plan_is_drawn_once_and_a_changed_one_again(site, renders):
    client, out = site
    client.put("/compose/layers", json={"layers": [LAYER]})

    first = client.post("/compose/plan", json={"fps": 10})
    again = client.post("/compose/plan", json={"fps": 20})
    assert first.status_code == again.status_code == 200
    assert len(renders) == 1

    for dx in (3, 6, 9):
        client.put("/compose/layers", json={"layers": [{**LAYER, "dx": dx}]})
        assert client.post("/compose/plan", json={"fps": 10}).status_code == 200
    assert len(renders) == 4
    # The one shown and the one before it are kept, and nothing half drawn.
    kept = list((out / "compose" / "walk-drawn").iterdir())
    assert len(kept) == compose.DRAWN_KEPT and all(folder.is_dir() for folder in kept)
    assert all(len(list(folder.glob("*.png"))) == 4 for folder in kept)


def test_an_anchor_moved_is_drawn_again(site, renders, tmp_path):
    client, _ = site
    client.put("/compose/layers", json={"layers": [LAYER]})
    client.post("/compose/plan", json={"fps": 10})

    anchored(tmp_path / "walk", {n: [10, 12] for n in range(4)})
    client.post("/compose/plan", json={"fps": 10})

    assert len(renders) == 2


def test_two_plans_at_once_both_answer(site, monkeypatch):
    client, out = site
    client.put("/compose/layers", json={"layers": [LAYER]})
    together = Barrier(2, timeout=10)
    real = compose.render

    def side_by_side(*args, **knobs):
        together.wait()  # both found nothing drawn, and draw at the same time
        return real(*args, **knobs)

    monkeypatch.setattr(compose, "render", side_by_side)
    with ThreadPoolExecutor(2) as pool:
        asked = [pool.submit(client.post, "/compose/plan", json={"fps": 10}) for _ in range(2)]
        answers = [one.result() for one in asked]

    assert [answer.status_code for answer in answers] == [200, 200]
    assert len(list((out / "compose" / "walk-drawn").iterdir())) == 1


def test_layers_of_another_set_are_refused(site):
    client, out = site
    stale = client.put("/compose/layers", json={"layers": [LAYER], "revision": "another"})
    assert stale.status_code == 409 and stale.json()["code"] == "conflict.stale"
    assert not (out / "compose" / "walk.json").exists()
