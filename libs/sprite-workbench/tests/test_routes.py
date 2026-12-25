"""The stage routes over HTTP: what the pages ask and what the saves write."""

from __future__ import annotations

import base64
import json
from io import BytesIO
from pathlib import Path

import pytest
from conftest import runs_of_frames
from fastapi.testclient import TestClient
from PIL import Image

from sprite_workbench import SaveFlow, Workbench, create_app
from sprite_workbench.refusals import CODES

RUNS = 3
PER_RUN = 4


class Refused(Exception):
    """A GET the server said no to, with its status and its message."""

    def __init__(self, code: int, error: str) -> None:
        super().__init__(f"{code}: {error}")
        self.code = code
        self.error = error


@pytest.fixture(scope="module")
def frames(tmp_path_factory) -> Path:
    """Three distinct shots, four near-identical frames each."""
    folder = tmp_path_factory.mktemp("frames")
    runs_of_frames(folder, seeds=[1, 2, 3], per_run=PER_RUN)
    return folder


def get(client: TestClient, path: str) -> tuple[int, str, bytes]:
    response = client.get(path)
    if response.status_code >= 400:
        raise Refused(response.status_code, response.json().get("message", ""))
    return response.status_code, response.headers.get("Content-Type", ""), response.content


def get_json(client: TestClient, path: str) -> tuple[int, dict]:
    response = client.get(path)
    return response.status_code, response.json()


def post(client: TestClient, path: str, payload: dict) -> tuple[int, dict]:
    response = client.post(path, json=payload)
    return response.status_code, response.json()


@pytest.fixture()
def site(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    with TestClient(create_app(workbench)) as client:
        yield client, workbench, tmp_path / "out"


@pytest.fixture()
def library_site(frames, tmp_path):
    """The same stages, saving through a flow that copies into `tmp_path / "assets"`."""
    workbench = Workbench(frames, output_root=tmp_path / "out")
    library = tmp_path / "assets"
    flow = SaveFlow(library_root=lambda: library)
    with TestClient(create_app(workbench, flow)) as client:
        yield client, workbench, library


def test_the_pick_endpoints_serve_the_folder(site):
    base, _, _ = site

    status, _, body = get(base, "/pick/frames.json")
    assert json.loads(body)["count"] == RUNS * PER_RUN

    status, content_type, thumb = get(base, "/pick/thumb/0?w=160")
    assert status == 200
    assert content_type == "image/jpeg"
    assert thumb[:2] == b"\xff\xd8"

    status, content_type, frame = get(base, "/pick/frame/0")
    assert status == 200
    assert content_type == "image/png"

    with pytest.raises(Refused) as exc:
        get(base, "/pick/thumb/999")
    assert exc.value.code == 404


@pytest.mark.parametrize(
    ("stage", "paths"),
    [
        ("pick", ["/pick/thumb/", "/pick/frame/"]),
        ("animate", ["/animate/thumb/", "/animate/frame/"]),
        ("compose", ["/compose/base/", "/compose/base-thumb/"]),
    ],
)
def test_a_picture_asked_for_another_sets_frames_is_refused(site, stage, paths):
    """The browser keeps these: another set's frame answered here would be shown as this one's."""
    base, workbench, _ = site
    post(base, "/pack/save", {})
    shown = workbench.stage_revision(stage)
    for path in paths:
        assert get(base, f"{path}0?v={shown}")[0] == 200
        # Past the end too: it is the set that has moved, not the frame that is missing.
        for index in (0, 999):
            with pytest.raises(Refused) as exc:
                get(base, f"{path}{index}?v=another")
            assert exc.value.code == 409


def test_regrouping_over_http_changes_the_runs(site):
    base, _, _ = site

    status, payload = post(
        base,
        "/pick/group",
        {
            "unique": True,
            "threshold": 64,
            "compare": "last",
            "scenes": False,
            "scene_threshold": 0.25,
            "pick": "first",
        },
    )

    assert status == 200
    assert all(frame["group"] == 0 for frame in payload["frames"])


def test_a_body_without_knobs_is_refused_rather_than_guessed_at(site):
    base, _, _ = site
    status, payload = post(base, "/pick/group", {})
    assert status == 400
    assert "missing knob" in payload["message"]


def test_picking_by_number_answers_the_stretch_and_refuses_no_frames(site):
    base, _, _ = site
    knobs = {
        "unique": True,
        "threshold": 5,
        "compare": "last",
        "scenes": False,
        "scene_threshold": 0.25,
        "pick": "first",
        "by": "count",
        "count": 2,
        "within": [0, 3],
    }
    status, payload = post(base, "/pick/group", knobs)
    assert status == 200
    assert payload["knobs"]["within"] == [0, 3]
    assert payload["stretch"] == {"first": 0, "last": 3, "source": "given"}

    status, _ = post(base, "/pick/group", {**knobs, "count": 0})
    assert status == 400


def test_saving_picks_writes_and_re_aims_the_chain(site):
    base, workbench, root = site

    status, payload = post(base, "/pick/save", {"indices": [0, 4, 8]})
    assert status == 200
    assert payload["written"] == 3

    picked = root / "versions" / workbench.folder.name / "2"
    assert payload["output"] == str(picked)
    assert payload["version"]["n"] == 2
    assert sorted(p.name for p in picked.glob("frame_*")) == [
        "frame_000000.png",
        "frame_000004.png",
        "frame_000008.png",
    ]

    state = workbench.state()
    assert state["stages"]["pack"]["input"] == str(picked)
    assert state["stages"]["pack"]["count"] == 3

    status, payload = get_json(base, "/versions.json")
    assert status == 200
    assert payload["current"] == 2
    assert [v["n"] for v in payload["versions"]] == [2, 1]

    status, payload = post(base, "/versions/1/current", {})
    assert status == 200
    assert payload["current"] == 1 and payload["made"]["n"] == 1
    assert [v["n"] for v in payload["versions"]] == [2, 1]
    assert workbench.state()["stages"]["pack"]["count"] == RUNS * PER_RUN

    status, payload = post(base, "/versions/9/current", {})
    assert status == 404 and payload["code"] == "versions.no_version"


def test_saving_an_empty_selection_is_refused(site):
    base, _, _ = site
    status, payload = post(base, "/pick/save", {"indices": []})
    assert status == 400
    assert "nothing is selected" in payload["message"]


def layer_png(size: tuple[int, int], pixels: dict) -> str:
    """An RGBA PNG data URL of `size` with only the given pixels set."""
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    for xy, rgba in pixels.items():
        image.putpixel(xy, rgba)
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def _check_edit_serves_and_previews(base):
    status, _, body = get(base, "/edit/frames.json")
    assert status == 200
    assert json.loads(body)["count"] == RUNS * PER_RUN

    status, content_type, body = get(base, "/edit/source/0?w=64")
    assert status == 200
    assert content_type == "image/png"
    with Image.open(BytesIO(body)) as opened:
        assert opened.width == 64
        assert opened.mode == "RGBA"

    status, _, body = get(base, "/edit/frame/0?everywhere=true&soft=4&despill=true")
    assert status == 200
    assert body[:8] == b"\x89PNG\r\n\x1a\n"

    with pytest.raises(Refused) as exc:
        get(base, "/edit/frame/0?tolerance=-1")
    assert exc.value.code == 400
    assert "tolerance must be >= 0" in exc.value.error

    # The page sends every knob whatever the method; a hard method drops the fades.
    status, _, body = get(base, "/edit/frame/0?method=pixel&grid=auto&soft=4&despill=true")
    assert status == 200
    with Image.open(BytesIO(body)) as opened:
        assert {v for v, n in enumerate(opened.getchannel("A").histogram()) if n} <= {0, 255}

    with pytest.raises(Refused) as exc:
        get(base, "/edit/frame/0?method=magic")
    assert exc.value.code == 400
    assert "method must be one of" in exc.value.error


def _check_edit_save_refusals(base, cutouts):
    # The refusals come before anything is written, so no 409 gets in the way.
    status, payload = post(base, "/edit/save", {"frames": {"0": {"paint": "nope"}}})
    assert status == 400
    assert "paint for frame 0 must be a PNG data URL" in payload["message"]
    status, payload = post(base, "/edit/save", {"frames": {"0": {"mask": layer_png((8, 8), {})}}})
    assert status == 400
    assert "mask for frame 0 is 8x8" in payload["message"]
    status, payload = post(base, "/edit/save", {"frames": [1]})
    assert status == 400
    assert not cutouts.exists()


def _check_edit_save_writes(base, workbench, cutouts) -> dict:
    with Image.open(next(iter(sorted(workbench.folder.glob("*.png"))))) as opened:
        size = opened.size
    status, payload = post(
        base,
        "/edit/save",
        {
            "frames": {
                "0": {"key": {"soft": 4}},
                "1": {
                    "mask": layer_png(size, {(1, 1): (255, 255, 255, 255)}),
                    "paint": layer_png(size, {(2, 2): (0, 0, 255, 255)}),
                },
            }
        },
    )
    assert status == 200
    assert payload["written"] == RUNS * PER_RUN
    assert payload["keyed"] == 1
    assert payload["edited"] == 1
    assert payload["output"] == str(cutouts)
    assert len(list(cutouts.glob("frame_*.png"))) == RUNS * PER_RUN
    with Image.open(cutouts / "frame_000001.png") as edited:
        assert edited.getpixel((1, 1))[3] == 255
        assert edited.getpixel((3, 3))[3] == 0
        assert edited.getpixel((2, 2)) == (0, 0, 255, 255)
    return payload


def _check_edit_save_re_aims(base, workbench, root, payload):
    version = root / "versions" / workbench.folder.name / str(payload["version"]["n"])
    state = workbench.state()
    assert state["stages"]["pack"]["input"] == str(version)
    assert state["stages"]["compose"]["input"] == str(version)
    assert state["stages"]["pack"]["count"] == RUNS * PER_RUN

    status, payload = post(base, "/edit/save", {})
    assert status == 409
    assert "save with overwrite on" in payload["message"]


def test_the_edit_endpoints_serve_originals_key_previews_and_save(site):
    base, workbench, root = site
    cutouts = root / "cutouts" / workbench.folder.name
    _check_edit_serves_and_previews(base)
    _check_edit_save_refusals(base, cutouts)
    payload = _check_edit_save_writes(base, workbench, cutouts)
    _check_edit_save_re_aims(base, workbench, root, payload)


def test_the_pack_endpoints_lay_out_and_compose(site):
    base, workbench, root = site

    status, payload = post(base, "/pack/layout", {"mode": "grid", "columns": 3})
    assert status == 200
    assert payload["sheet"]["columns"] == 3
    assert len(payload["frames"]) == RUNS * PER_RUN

    response = base.post("/pack/preview", json={"mode": "grid", "columns": 3})
    assert response.headers["Content-Type"] == "image/png"
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"

    status, payload = post(base, "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    assert payload["output"].endswith(workbench.folder.name + ".png")
    assert (root / "sheets" / (workbench.folder.name + ".png")).is_file()

    status, payload = post(base, "/pack/save", {"mode": "grid"})
    assert status == 409
    assert "already exists" in payload["message"]


def test_a_picture_is_kept_for_the_sheet_and_served_back(site):
    base, workbench, root = site
    buffer = BytesIO()
    Image.new("RGBA", (12, 10), (200, 40, 40, 255)).save(buffer, "PNG")

    response = base.post(
        "/pack/pictures/fire ball.png",
        content=buffer.getvalue(),
        headers={"Content-Type": "image/png"},
    )
    assert response.status_code == 200
    assert response.json() == {"picture": "fire ball", "width": 12, "height": 10}
    kept = root / "pack" / f"{workbench.pack.folder.name}-pictures" / "fire ball.png"
    assert kept.is_file()

    _, kind, body = get(base, "/pack/pictures/fire ball")
    assert kind == "image/png" and body == kept.read_bytes()
    status, payload = post(base, "/pack/layout", {"sets": [{"picture": "fire ball"}]})
    assert status == 200
    assert payload["sets"][1]["picture"] == "fire ball"
    with pytest.raises(Refused) as gone:
        get(base, "/pack/pictures/nothing")
    assert gone.value.code == 404
    assert base.post("/pack/pictures/x.png", content=b"nope").status_code == 400


def test_animate_waits_for_a_saved_sheet(site):
    base, _, _ = site

    status, _, body = get(base, "/animate/state.json")
    assert json.loads(body) == {
        "sheet": None,
        "count": 0,
        "animations": [],
        "sets": [],
        "behind": False,
        "revision": "none",
    }
    status, payload = post(base, "/animate/plan", {"format": "gif"})
    assert status == 409
    assert "no saved sheet yet; pack it first" in payload["message"]


def _check_animate_plans_and_frames(base):
    status, plan = post(base, "/animate/plan", {"format": "gif", "fps": 10})
    assert status == 200
    assert plan["order"] == list(range(RUNS * PER_RUN))
    assert plan["durations"] == [100] * (RUNS * PER_RUN)

    status, plan = post(
        base,
        "/animate/plan",
        {"format": "gif", "duration": 100, "repeats": ["0=2"]},
    )
    assert status == 200
    assert plan["order"] == [0, 0, *range(1, RUNS * PER_RUN)]
    assert plan["played"] == RUNS * PER_RUN + 1

    status, content_type, frame = get(base, "/animate/frame/0")
    assert status == 200
    assert content_type == "image/png"

    status, content_type, thumb = get(base, "/animate/thumb/0?w=96")
    assert status == 200
    assert content_type == "image/jpeg"
    assert thumb[:2] == b"\xff\xd8"

    with pytest.raises(Refused) as exc:
        get(base, "/animate/thumb/999")
    assert exc.value.code == 404


def _check_animate_save_names_the_animation(base, workbench, root):
    status, plan = post(base, "/animate/plan", {"frames": [2, 0], "duration": 100})
    assert plan["order"] == [2, 0] and plan["base"] == [2, 0]

    # Saving stores the animation in the sheet's atlas, by name.
    knobs = {"frames": [0, 1, 2], "fps": 10, "holds": ["last=400"]}
    status, payload = post(base, "/animate/save", {"name": "idle", "knobs": knobs})
    assert status == 200
    assert payload["name"] == "idle"
    atlas = json.loads((root / "sheets" / (workbench.folder.name + ".json")).read_text())
    assert atlas["animations"] == [
        {
            "name": "idle",
            "frames": [0, 1, 2],
            "durations": [100, 100, 400],
            "loop": 0,
            "knobs": knobs,
        }
    ]


def _check_animate_save_renames(base):
    status, payload = post(
        base, "/animate/save", {"name": "idle", "previous": "idle", "knobs": {"frames": [3]}}
    )
    assert status == 200, payload
    assert payload["animations"][0]["frames"] == [3]
    status, payload = post(
        base, "/animate/save", {"name": "walk", "previous": "idle", "knobs": {"frames": [3, 4]}}
    )
    assert [a["name"] for a in payload["animations"]] == ["walk"]
    post(base, "/animate/save", {"name": "hurt", "knobs": {"frames": [5]}})
    status, payload = post(base, "/animate/save", {"name": "hurt", "previous": "walk", "knobs": {}})
    assert status == 400
    assert "already has an animation called 'hurt'" in payload["message"]
    status, payload = post(base, "/animate/save", {"name": "../x", "knobs": {}})
    assert status == 400


def _check_animate_export_and_order(base, workbench, root):
    # A preview file of one is written apart, named by the sheet and the animation.
    status, payload = post(base, "/animate/export", {"name": "walk", "knobs": {"format": "gif"}})
    assert status == 200
    assert payload["animation"]["frames"] == 2
    assert (root / "anims" / f"{workbench.folder.name}.walk.gif").is_file()

    # The list's order is kept, as given; every animation is named once or it is refused.
    status, payload = post(base, "/animate/order", {"names": ["hurt", "walk"]})
    assert status == 200, payload
    assert [a["name"] for a in payload["animations"]] == ["hurt", "walk"]
    assert payload["animations"][1]["frames"] == [3, 4]
    status, payload = post(base, "/animate/order", {"names": ["hurt"]})
    assert status == 400
    assert payload["code"] == "animate.order_mismatch"

    status, payload = post(base, "/animate/remove", {"name": "walk"})
    assert [a["name"] for a in payload["animations"]] == ["hurt"]
    status, _, body = get(base, "/animate/state.json")
    assert [a["name"] for a in json.loads(body)["animations"]] == ["hurt"]


def test_the_animate_endpoints_plan_play_and_save(site):
    base, workbench, root = site
    assert post(base, "/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    _check_animate_plans_and_frames(base)
    _check_animate_save_names_the_animation(base, workbench, root)
    _check_animate_save_renames(base)
    _check_animate_export_and_order(base, workbench, root)


# ---- the library: copies at save time ----------------------------------------


def test_saving_with_a_library_set_copies_the_sheet_and_its_atlas_into_it(library_site):
    base, workbench, library = library_site

    status, payload = post(base, "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    copy = Path(payload["library_copy"])
    name = f"{workbench.folder.name}-{workbench.folder.name}"
    assert copy == library / "sheets" / (name + ".png")
    assert copy.is_file()
    assert copy.with_suffix(".json").is_file()  # the atlas travelled too
    assert not copy.with_name(copy.name + ".part").exists()


def test_an_animation_reaches_the_library_sheet_and_its_preview_file_the_anims(library_site):
    base, workbench, library = library_site
    post(base, "/pack/save", {"mode": "grid", "columns": 3, "exports": ["godot"]})
    name = f"{workbench.folder.name}-{workbench.folder.name}"

    post(base, "/animate/save", {"name": "run", "knobs": {"frames": [0, 1]}})
    copied = json.loads((library / "sheets" / (name + ".json")).read_text())
    assert [a["name"] for a in copied["animations"]] == ["run"]
    assert '&"run"' in (library / "sheets" / (name + ".tres")).read_text(encoding="utf-8")

    status, payload = post(base, "/animate/export", {"name": "run", "knobs": {"format": "gif"}})
    assert status == 200
    copy = Path(payload["library_copy"])
    assert copy == library / "anims" / f"{name}.run.gif"
    assert copy.is_file()
    assert copy.with_suffix(".json").is_file()


def test_a_name_already_in_the_library_skips_the_copy_and_says_so(library_site):
    base, workbench, library = library_site
    name = f"{workbench.folder.name}-{workbench.folder.name}"
    claimed = library / "sheets" / (name + ".png")
    claimed.parent.mkdir(parents=True)
    claimed.write_bytes(b"someone else's")

    # The save itself is not refused: the project's own output is written.
    status, payload = post(base, "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    assert payload["library_copy"] is None
    assert "already in the library" in payload["note"]
    assert claimed.read_bytes() == b"someone else's"
    assert Path(payload["output"]).is_file()


def test_without_a_library_a_save_stays_in_the_project(site):
    base, _, _ = site

    status, payload = post(base, "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    assert payload["library_copy"] is None
    assert payload["note"] is None


def test_a_bad_animate_knob_is_a_400_not_a_crash(site):
    base, _, _ = site
    post(base, "/pack/save", {})
    status, payload = post(base, "/animate/plan", {"format": "avi"})
    assert status == 400
    assert "format must be one of" in payload["message"]


def test_routes_needing_a_folder_answer_409_when_none_is_open():
    with TestClient(create_app(None)) as base:
        status, payload = post(base, "/pick/group", {})
        assert status == 409
        assert "no folder open" in payload["message"]

        with pytest.raises(Refused) as exc:
            get(base, "/pick/frames.json")
        assert exc.value.code == 409


def test_an_unknown_route_is_a_404_in_the_same_shape(site):
    base, _, _ = site

    with pytest.raises(Refused) as exc:
        get(base, "/no-such-route")
    assert exc.value.code == 404
    assert exc.value.error == "no /no-such-route"


def test_the_resize_preview_answers_the_frame_and_the_save_writes_it(site):
    base, workbench, root = site
    size = {"width": 16, "height": 16, "resample": "nearest"}

    status, payload = post(base, "/edit/resize", {"index": 1, "size": size})
    assert status == 200
    assert payload["to"] == [16, 16] and payload["size"] == "16x16"
    assert payload["image"].startswith("data:image/png;base64,")
    with Image.open(BytesIO(base64.b64decode(payload["image"].split(",", 1)[1]))) as preview:
        assert preview.size == (16, 16)

    status, payload = post(
        base, "/edit/resize", {"index": 0, "size": {"width": 16, "fit": "squash"}}
    )
    assert status == 400 and "fit must be one of" in payload["message"]
    status, payload = post(base, "/edit/resize", {"index": 0})
    assert status == 400 and "needs a size" in payload["message"]
    status, payload = post(base, "/edit/resize", {"index": RUNS * PER_RUN, "size": size})
    assert status == 404

    status, payload = post(base, "/edit/save", {"size": size})
    assert status == 200
    assert payload["resize"]["to"] == [16, 16]
    cutouts = root / "cutouts" / workbench.folder.name
    with Image.open(cutouts / "frame_000001.png") as saved:
        assert saved.size == (16, 16)


def test_the_edit_size_survey_answers_a_height_per_frame(site):
    base, _, _ = site
    status, payload = post(base, "/edit/size", {})
    assert status == 200
    assert len(payload["frames"]) == RUNS * PER_RUN
    assert payload["scales"] is None and payload["flag"] == 10
    assert all(frame["height"] > 0 for frame in payload["frames"])

    status, payload = post(base, "/edit/size", {"normalise": {"target": 20, "flag": 5}})
    assert status == 200
    assert payload["target"] == 20 and payload["flag"] == 5
    assert len(payload["scales"]) == RUNS * PER_RUN

    status, payload = post(base, "/edit/size", {"normalise": {"anchor": "side"}})
    assert status == 400 and "anchor must be" in payload["message"]


def test_the_pick_sizes_cover_every_frame_of_the_folder(site):
    base, _, _ = site
    _, _, body = get(base, "/pick/sizes.json?flag=15")
    payload = json.loads(body)
    assert payload["flag"] == 15
    assert len(payload["frames"]) == RUNS * PER_RUN
    assert {"height", "width", "top", "foot", "left"} <= payload["frames"][0].keys()
    with pytest.raises(Refused) as exc:
        get(base, "/pick/sizes.json?flag=0")
    assert exc.value.code in (400, 422)


def test_an_edit_write_made_on_other_frames_than_the_page_opened_with_is_refused(site):
    base, workbench, out = site
    opened_with = workbench.state()["stages"]["edit"]["revision"]

    # The same page, before anything changed upstream: fine, and a page that names none is not checked.
    assert (
        post(base, "/edit/resize", {"index": 0, "size": {"width": 8}, "revision": opened_with})[0]
        == 200
    )
    assert post(base, "/edit/resize", {"index": 0, "size": {"width": 8}})[0] == 200

    # Picks saved again upstream put other frames under the same folder.
    assert post(base, "/pick/save", {"indices": [0, 5]})[0] == 200

    for path, body in (
        ("/edit/save", {"frames": {}, "revision": opened_with}),
        ("/edit/work", {"frames": {"0": None}, "revision": opened_with}),
        ("/edit/resize", {"index": 0, "size": {"width": 8}, "revision": opened_with}),
    ):
        status, payload = post(base, path, body)
        assert status == 409 and "have changed since this page opened" in payload["message"]
    assert not (out / "cutouts").exists()

    current = workbench.state()["stages"]["edit"]["revision"]
    assert current != opened_with
    assert post(base, "/edit/save", {"frames": {}, "revision": current})[0] == 200


@pytest.mark.parametrize(
    "path", ["/edit/source/-1", "/edit/frame/-1", "/pick/thumb/-1", "/pick/frame/-1"]
)
def test_a_negative_frame_index_is_no_such_frame_not_the_last_one(site, path):
    base, _, _ = site

    with pytest.raises(Refused) as exc:
        get(base, path)

    assert exc.value.code == 404


def test_the_edit_work_is_kept_and_read_back(site):
    base, workbench, out = site
    revision = workbench.state()["stages"]["edit"]["revision"]
    size = Image.open(workbench.edit.paths[0]).size
    mask = layer_png(size, {(0, 0): (255, 255, 255, 255)})

    status, payload = post(
        base, "/edit/work", {"frames": {"0": {"mask": mask}, "1": None}, "revision": revision}
    )
    assert status == 200 and payload["kept"] == 2 and payload["at"]

    _, kind, body = get(base, "/edit/work.json")
    found = json.loads(body)
    assert kind.startswith("application/json")
    assert found["frames"] == {
        "0": {"source": None, "layers": [{"id": "mask", "kind": "mask", "png": mask}]}
    }
    assert found["behind"] is True and found["cutouts"] is False

    status, payload = post(
        base, "/edit/work", {"frames": {"0": {"mask": "nope"}}, "revision": revision}
    )
    assert status == 400 and "mask for frame 0" in payload["message"]


def test_a_save_takes_a_layer_stack_as_well_as_the_first_format(site):
    base, workbench, out = site
    size = Image.open(workbench.edit.paths[0]).size
    gone = layer_png(size, {})  # a mask with nothing kept: the frame is cleared
    stack = {"source": None, "layers": [{"id": "mask", "kind": "mask", "png": gone}]}

    status, payload = post(base, "/edit/save", {"frames": {"0": stack}})

    assert status == 200 and payload["edited"] == 1
    assert payload["cleared"] > 0


def test_versions_space_and_forgetting_some_over_http(site):
    base, workbench, root = site
    for chosen in ([0, 4], [0], [1]):
        post(base, "/pick/save", {"indices": chosen})
    workbench.version_holds = lambda: {3: {"why": "sheet", "name": "walk"}}

    status, payload = get_json(base, "/versions/space.json")
    assert status == 200
    assert [row["n"] for row in payload["versions"]] == [4, 3, 2, 1]
    assert payload["versions"][1]["kept"] == {"why": "sheet", "name": "walk"}
    assert payload["removable"] == payload["versions"][2]["bytes"] > 0

    status, payload = post(base, "/versions/forget", {"numbers": [3]})
    assert status == 409 and payload["code"] == "versions.in_use"
    status, payload = post(base, "/versions/forget", {"numbers": [4]})
    assert status == 400 and payload["code"] == "versions.keep_this_one"

    status, payload = post(base, "/versions/forget", {"numbers": [2]})
    assert status == 200 and [v["n"] for v in payload["versions"]] == [4, 3, 1]
    assert not (root / "versions" / workbench.folder.name / "2").exists()
    response = base.delete("/versions/3")
    assert response.status_code == 409


PICK_KNOBS = {
    "unique": True,
    "threshold": 5,
    "compare": "last",
    "scenes": False,
    "scene_threshold": 0.25,
    "pick": "first",
}


@pytest.mark.parametrize(
    "path, knobs, code",
    [
        ("/pick/group", {**PICK_KNOBS, "threshold": 65}, "pick.threshold_range"),
        ("/pick/group", {**PICK_KNOBS, "compare": "next"}, "pick.compare_unknown"),
        ("/pick/group", {**PICK_KNOBS, "scene_threshold": 2}, "pick.scene_threshold_range"),
        ("/pack/layout", {"columns": 2, "rows": 2}, "pack.grid_too_small"),
        ("/pack/layout", {"cell": "8x8"}, "pack.sprite_over_cell"),
        ("/pack/layout", {"mode": "packed", "max_width": 10}, "pack.sprite_too_wide"),
        ("/pack/layout", {"mode": "packed", "margin": 9, "max_width": 10}, "pack.margin_too_wide"),
        ("/pack/snap-preview", {"pixel_snap": True, "index": "x"}, "pack.not_whole"),
        ("/animate/plan", {"fps": "fast"}, "animate.fps_invalid"),
        ("/animate/plan", {"fps": 0}, "animate.fps_invalid"),
        ("/animate/plan", {"duration": "long"}, "pack.not_whole"),
        ("/animate/plan", {"duration": 0}, "pack.below_minimum"),
        ("/animate/plan", {"durations": "abc"}, "animate.durations_malformed"),
        ("/animate/plan", {"durations": "0"}, "animate.duration_too_short"),
        ("/animate/plan", {"durations": "80,90,100,110,120"}, "animate.durations_misfit"),
        ("/animate/plan", {"holds": ["x"]}, "animate.hold_malformed"),
        ("/animate/plan", {"holds": 5}, "animate.hold_malformed"),
        ("/animate/plan", {"holds": ["4-2=100"]}, "animate.hold_backwards"),
        ("/animate/plan", {"holds": ["99=100"]}, "animate.hold_outside"),
        ("/animate/plan", {"repeats": ["x"]}, "animate.repeat_malformed"),
        ("/animate/plan", {"repeats": ["4-2=2"]}, "animate.repeat_backwards"),
        ("/animate/plan", {"repeats": ["99=2"]}, "animate.repeat_outside"),
        ("/animate/plan", {"repeats": ["1=0"]}, "animate.repeat_too_few"),
        ("/animate/plan", {"scale": [2]}, "animate.scale_not_number"),
    ],
)
def test_a_bad_knob_is_a_coded_refusal_not_an_error_of_the_server(site, path, knobs, code):
    base, workbench, _ = site
    if path.startswith("/animate"):
        workbench.pack.save({}, workbench.sheet_output())
        workbench.note_saved_sheet()

    status, refused = post(base, path, knobs)

    assert (status, refused["code"]) == (400, code), refused
    assert code in CODES


def test_a_key_colour_that_is_none_is_a_coded_refusal(site):
    base, _, _ = site
    status, refused = get_json(base, "/edit/frame/0?color=sparkly")
    assert (status, refused["code"]) == (400, "pack.not_a_colour")


@pytest.mark.parametrize(
    "path", ["/edit/source/0?v=", "/edit/frame/0?v=", "/edit/work.json?v=", "/pick/sizes.json?v="]
)
def test_a_frame_asked_of_another_set_is_refused_and_not_kept_by_the_browser(site, path):
    base, workbench, _ = site
    stage = "pick" if path.startswith("/pick") else "edit"
    assert base.get(path + workbench.stage_revision(stage)).status_code == 200

    stale = base.get(path + "another")

    assert stale.status_code == 409 and stale.json()["code"] == "conflict.stale"
    assert "max-age" not in stale.headers.get("Cache-Control", "")


def test_the_sheets_animations_are_written_only_from_a_page_that_shows_the_sheet(site):
    base, workbench, _ = site
    workbench.pack.save({}, workbench.sheet_output())
    workbench.note_saved_sheet()
    shown = json.loads(get(base, "/animate/state.json")[2])["revision"]

    for path, body in [
        ("/animate/save", {"name": "walk", "knobs": {"fps": 8}}),
        ("/animate/order", {"names": []}),
        ("/animate/remove", {"name": "walk"}),
        ("/animate/export", {"name": "walk", "knobs": {}}),
    ]:
        status, refused = post(base, path, {**body, "revision": "another"})
        assert (status, refused["code"]) == (409, "conflict.stale"), path

    # A flip writes the picture again, so each answer says the revision the next write names.
    walk = {"name": "walk", "knobs": {"fps": 8}, "revision": shown}
    status, stored = post(base, "/animate/save", walk)
    assert status == 200, stored
    flip = {"name": "walk_left", "flip_of": "walk", "revision": stored["revision"]}
    status, flipped = post(base, "/animate/save", flip)
    assert status == 200, flipped
    assert flipped["revision"] == json.loads(get(base, "/animate/state.json")[2])["revision"]
    gone = {"name": "walk_left", "revision": flipped["revision"]}
    assert post(base, "/animate/remove", gone)[0] == 200
