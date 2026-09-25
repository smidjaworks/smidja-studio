"""The workbench server: the page, every stage's endpoints, and the command."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import pytest
from PIL import Image

from sprite_workbench.chain import Workbench
from sprite_workbench.server import workbench_server

from conftest import VIDEO_FRAMES, runs_of_frames

RUNS = 3
PER_RUN = 4


@pytest.fixture(scope="module")
def frames(tmp_path_factory) -> Path:
    """Three distinct shots, four near-identical frames each."""
    folder = tmp_path_factory.mktemp("frames")
    runs_of_frames(folder, seeds=[1, 2, 3], per_run=PER_RUN)
    return folder


def get(url: str, timeout: float = 10) -> tuple[int, str, bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return (
            response.status,
            response.headers.get("Content-Type", ""),
            response.read(),
        )


def post(
    url: str, payload: dict, timeout: float = 10, headers: dict | None = None
) -> tuple[int, dict]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


@pytest.fixture()
def site(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    server = workbench_server(
        workbench,
        projects_path=tmp_path / "config" / "projects.json",
        gallery_path=tmp_path / "config" / "library.json",
        settings_path=tmp_path / "config" / "settings.json",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}", workbench, tmp_path / "out"
    server.shutdown()
    server.server_close()
    thread.join(timeout=10)


def test_the_page_and_its_modules_are_served(site):
    base, _, _ = site

    status, content_type, page = get(base + "/")
    assert status == 200
    assert "text/html" in content_type
    assert b"app.js" in page and b"importmap" in page

    for asset, kind in (
        ("/app.js", "text/javascript"),
        ("/components.js", "text/javascript"),
        ("/stages/pick.js", "text/javascript"),
        ("/stages/edit/index.js", "text/javascript"),
        ("/api.js", "text/javascript"),
        ("/stages/extract.js", "text/javascript"),
        ("/library.js", "text/javascript"),
        ("/chrome.js", "text/javascript"),
        ("/vendor/preact.module.js", "text/javascript"),
        ("/style.css", "text/css"),
    ):
        status, content_type, body = get(base + asset)
        assert status == 200, asset
        assert content_type.startswith(kind), asset
        assert body

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/no-such-file.js")
    assert exc.value.code == 404


def test_the_chain_arrives_as_state(site):
    base, workbench, _ = site

    status, _, body = get(base + "/state.json")
    state = json.loads(body)

    assert status == 200
    assert state["input"] == str(workbench.folder)
    assert state["stages"]["pick"]["count"] == RUNS * PER_RUN
    assert state["stages"]["edit"]["count"] == RUNS * PER_RUN
    assert state["stages"]["pack"]["count"] == RUNS * PER_RUN
    assert state["stages"]["animate"]["count"] == RUNS * PER_RUN


def test_the_pick_endpoints_serve_the_folder(site):
    base, _, _ = site

    status, _, body = get(base + "/pick/frames.json")
    assert json.loads(body)["count"] == RUNS * PER_RUN

    status, content_type, thumb = get(base + "/pick/thumb/0?w=160")
    assert status == 200
    assert content_type == "image/jpeg"
    assert thumb[:2] == b"\xff\xd8"

    status, content_type, frame = get(base + "/pick/frame/0")
    assert status == 200
    assert content_type == "image/png"

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/pick/thumb/999")
    assert exc.value.code == 404


def test_regrouping_over_http_changes_the_runs(site):
    base, _, _ = site

    status, payload = post(
        base + "/pick/group",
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
    status, payload = post(base + "/pick/group", {})
    assert status == 400
    assert "missing knob" in payload["error"]


def test_saving_picks_writes_and_re_aims_the_chain(site):
    base, workbench, root = site

    status, payload = post(base + "/pick/save", {"indices": [0, 4, 8]})
    assert status == 200
    assert payload["written"] == 3

    picked = root / "picked" / workbench.folder.name
    assert sorted(p.name for p in picked.glob("frame_*")) == [
        "frame_000000.png",
        "frame_000004.png",
        "frame_000008.png",
    ]

    _, _, body = get(base + "/state.json")
    state = json.loads(body)
    assert state["stages"]["pack"]["input"] == str(picked)
    assert state["stages"]["pack"]["count"] == 3


def test_saving_an_empty_selection_is_refused(site):
    base, _, _ = site
    status, payload = post(base + "/pick/save", {"indices": []})
    assert status == 400
    assert "nothing is selected" in payload["error"]


def layer_png(size: tuple[int, int], pixels: dict) -> str:
    """An RGBA PNG data URL of `size` with only the given pixels set."""
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    for xy, rgba in pixels.items():
        image.putpixel(xy, rgba)
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def test_the_edit_endpoints_serve_originals_key_previews_and_save(site):
    base, workbench, root = site

    status, _, body = get(base + "/edit/frames.json")
    assert status == 200
    assert json.loads(body)["count"] == RUNS * PER_RUN

    status, content_type, body = get(base + "/edit/source/0?w=64")
    assert status == 200
    assert content_type == "image/png"
    with Image.open(BytesIO(body)) as opened:
        assert opened.width == 64
        assert opened.mode == "RGBA"

    status, _, body = get(base + "/edit/frame/0?everywhere=true&soft=4&despill=true")
    assert status == 200
    assert body[:8] == b"\x89PNG\r\n\x1a\n"

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/edit/frame/0?tolerance=-1")
    assert exc.value.code == 400
    assert "tolerance must be >= 0" in json.loads(exc.value.read())["error"]

    # The refusals come before anything is written, so no 409 gets in the way.
    cutouts = root / "cutouts" / workbench.folder.name
    status, payload = post(base + "/edit/save", {"frames": {"0": {"paint": "nope"}}})
    assert status == 400
    assert "paint for frame 0 must be a PNG data URL" in payload["error"]
    status, payload = post(
        base + "/edit/save", {"frames": {"0": {"mask": layer_png((8, 8), {})}}}
    )
    assert status == 400
    assert "mask for frame 0 is 8x8" in payload["error"]
    status, payload = post(base + "/edit/save", {"frames": [1]})
    assert status == 400
    assert not cutouts.exists()

    with Image.open(next(iter(sorted(workbench.folder.glob("*.png"))))) as opened:
        size = opened.size
    status, payload = post(
        base + "/edit/save",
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

    _, _, body = get(base + "/state.json")
    state = json.loads(body)
    assert state["stages"]["pack"]["input"] == str(cutouts)
    assert state["stages"]["animate"]["input"] == str(cutouts)
    assert state["stages"]["pack"]["count"] == RUNS * PER_RUN

    status, payload = post(base + "/edit/save", {})
    assert status == 409
    assert "restart with --force" in payload["error"]

    _, _, body = get(base + "/gallery.json")
    assert json.loads(body)["entries"] == []


def test_the_pack_endpoints_lay_out_and_compose(site):
    base, workbench, root = site

    status, payload = post(base + "/pack/layout", {"mode": "grid", "columns": 3})
    assert status == 200
    assert payload["sheet"]["columns"] == 3
    assert len(payload["frames"]) == RUNS * PER_RUN

    request = urllib.request.Request(
        base + "/pack/preview",
        data=json.dumps({"mode": "grid", "columns": 3}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        assert response.headers["Content-Type"] == "image/png"
        assert response.read()[:8] == b"\x89PNG\r\n\x1a\n"

    status, payload = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    assert payload["output"].endswith(workbench.folder.name + ".png")
    assert (root / "sheets" / (workbench.folder.name + ".png")).is_file()

    status, payload = post(base + "/pack/save", {"mode": "grid"})
    assert status == 409
    assert "already exists" in payload["error"]


def test_the_animate_endpoints_plan_play_and_save(site):
    base, workbench, root = site

    status, plan = post(base + "/animate/plan", {"format": "gif", "fps": 10})
    assert status == 200
    assert plan["order"] == list(range(RUNS * PER_RUN))
    assert plan["durations"] == [100] * (RUNS * PER_RUN)

    status, plan = post(
        base + "/animate/plan",
        {"format": "gif", "duration": 100, "repeats": ["0=2"]},
    )
    assert status == 200
    assert plan["order"] == [0, 0, *range(1, RUNS * PER_RUN)]
    assert plan["played"] == RUNS * PER_RUN + 1

    status, content_type, frame = get(base + "/animate/frame/0")
    assert status == 200
    assert content_type == "image/png"

    status, content_type, thumb = get(base + "/animate/thumb/0?w=96")
    assert status == 200
    assert content_type == "image/jpeg"
    assert thumb[:2] == b"\xff\xd8"

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/animate/thumb/999")
    assert exc.value.code == 404

    status, payload = post(
        base + "/animate/save", {"format": "gif", "fps": 10, "holds": ["last=400"]}
    )
    assert status == 200
    animation = payload["animation"]
    assert animation["frames"] == RUNS * PER_RUN
    assert (root / "anims" / (workbench.folder.name + ".gif")).is_file()
    assert (root / "anims" / (workbench.folder.name + ".json")).is_file()


def test_saves_are_recorded_in_the_gallery(site):
    base, workbench, _ = site

    status, sheet_result = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    status, anim_result = post(
        base + "/animate/save", {"format": "gif", "fps": 10}
    )
    assert status == 200

    _, _, body = get(base + "/gallery.json")
    entries = {e["file"]: e for e in json.loads(body)["entries"]}

    sheet_entry = entries[sheet_result["output"]]
    assert sheet_entry["kind"] == "sheet"
    assert sheet_entry["exists"] is True
    assert sheet_entry["project_id"] is None  # a CLI-bootstrapped workbench
    assert sheet_entry["project_label"] == workbench.folder.name

    anim_entry = entries[anim_result["output"]]
    assert anim_entry["kind"] == "gif"
    assert anim_entry["count"] == RUNS * PER_RUN
    assert anim_entry["exists"] is True

    status, content_type, thumb = get(
        base + "/gallery/thumb/" + sheet_entry["id"] + "?w=64"
    )
    assert status == 200
    assert content_type == "image/jpeg"
    assert thumb[:2] == b"\xff\xd8"

    status, content_type, frame = get(base + "/gallery/frame/" + anim_entry["id"])
    assert status == 200
    assert content_type == "image/gif"

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/gallery/thumb/nope")
    assert exc.value.code == 404


def test_pick_saves_are_not_recorded_in_the_gallery(site):
    base, _, _ = site
    post(base + "/pick/save", {"indices": [0]})

    _, _, body = get(base + "/gallery.json")
    assert json.loads(body)["entries"] == []


def test_removing_a_gallery_entry_leaves_the_file_on_disk(site):
    base, _, _ = site
    status, sheet_result = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    _, _, body = get(base + "/gallery.json")
    entry_id = json.loads(body)["entries"][0]["id"]

    status, _ = post(base + "/gallery/remove", {"id": entry_id})
    assert status == 200

    _, _, body = get(base + "/gallery.json")
    assert json.loads(body)["entries"] == []
    assert Path(sheet_result["output"]).is_file()


def test_a_missing_gallery_file_shows_as_not_existing(site):
    base, _, _ = site
    status, sheet_result = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    Path(sheet_result["output"]).unlink()

    _, _, body = get(base + "/gallery.json")
    entry = json.loads(body)["entries"][0]
    assert entry["exists"] is False

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/gallery/frame/" + entry["id"])
    assert exc.value.code == 404


# ---- settings: the workbench's own knobs, and the library they name -----------


def test_the_settings_arrive_with_their_defaults(site):
    base, _, _ = site

    _, _, body = get(base + "/settings.json")

    assert json.loads(body) == {
        "library_path": None,
        "default_output_root": "out",
        "open_browser": True,
    }


def test_changing_a_setting_persists_it_and_leaves_the_rest_alone(site):
    base, _, _ = site

    status, payload = post(base + "/settings", {"open_browser": False})
    assert status == 200
    assert payload["open_browser"] is False

    _, _, body = get(base + "/settings.json")
    settings = json.loads(body)
    assert settings["open_browser"] is False
    assert settings["default_output_root"] == "out"
    assert settings["library_path"] is None


def test_an_unknown_setting_is_a_400(site):
    base, _, _ = site
    status, payload = post(base + "/settings", {"favourite_colour": "blue"})
    assert status == 400
    assert "not permitted" in payload["error"]


def test_a_library_path_that_is_a_file_is_a_400(site):
    base, _, root = site
    busy = root.parent / "busy.png"
    busy.write_bytes(b"not a folder")

    status, payload = post(base + "/settings", {"library_path": str(busy)})

    assert status == 400
    assert "not a directory" in payload["error"]


def test_setting_a_library_moves_the_index_into_the_folder(site):
    base, workbench, root = site
    library = root.parent / "assets"
    home_index = root.parent / "config" / "library.json"

    status, _ = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    assert home_index.is_file()

    status, payload = post(base + "/settings", {"library_path": str(library)})
    assert status == 200
    assert Path(payload["library_path"]) == library.resolve()

    # The index left the config dir and now lives beside what it describes.
    assert not home_index.exists()
    assert (library / "library.json").is_file()

    _, _, body = get(base + "/gallery.json")
    entries = json.loads(body)["entries"]
    assert len(entries) == 1
    assert entries[0]["file"] == str(root / "sheets" / (workbench.folder.name + ".png"))
    assert entries[0]["exists"] is True


def test_pointing_at_a_library_that_already_holds_an_index_merges(site):
    from sprite_workbench import gallery

    base, workbench, root = site
    library = root.parent / "travelled-in"
    library.mkdir()
    travelled = {
        "id": "travelled1",
        "kind": "sheet",
        "file": "sheets/old-machine.png",
        "manifest_file": "sheets/old-machine.json",
        "width": 8,
        "height": 8,
        "count": 1,
        "file_size": 1,
        "created": "2026-01-01T00:00:00+00:00",
        "project_path": "/elsewhere",
        "project_output_root": "/elsewhere/out",
        "project_label": "old-machine",
        "project_id": None,
    }
    gallery.save([travelled], library / "library.json")

    status, _ = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    status, _ = post(base + "/settings", {"library_path": str(library)})
    assert status == 200

    # Neither what the folder knew nor what this machine recorded is lost.
    _, _, body = get(base + "/gallery.json")
    entries = {e["id"]: e for e in json.loads(body)["entries"]}
    assert "travelled1" in entries
    # The relative entry resolves against the library it arrived with.
    assert entries["travelled1"]["file"] == str(library / "sheets" / "old-machine.png")
    assert any(e["file"].endswith(workbench.folder.name + ".png") for e in entries.values())


# ---- the library: copies at save time ----------------------------------------


def test_saving_with_a_library_set_copies_the_sheet_and_its_atlas_into_it(site):
    base, workbench, root = site
    library = root.parent / "assets"

    status, _ = post(base + "/settings", {"library_path": str(library)})
    assert status == 200
    status, payload = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    copy = Path(payload["library_copy"])
    name = f"{workbench.folder.name}-{workbench.folder.name}"
    assert copy == library / "sheets" / (name + ".png")
    assert copy.is_file()
    assert copy.with_suffix(".json").is_file()  # the atlas travelled too

    # The entry records the copy, durable in the library, as a relative path.
    _, _, body = get(base + "/gallery.json")
    entry = json.loads(body)["entries"][0]
    assert entry["file"] == str(copy)
    assert entry["exists"] is True

    status, content_type, thumb = get(base + "/gallery/thumb/" + entry["id"] + "?w=64")
    assert status == 200
    assert content_type == "image/jpeg"


def test_saving_an_animation_with_a_library_set_copies_into_anims(site):
    base, workbench, root = site
    library = root.parent / "assets"

    post(base + "/settings", {"library_path": str(library)})
    status, payload = post(base + "/animate/save", {"format": "gif", "fps": 10})
    assert status == 200

    copy = Path(payload["library_copy"])
    assert copy == library / "anims" / f"{workbench.folder.name}-{workbench.folder.name}.gif"
    assert copy.is_file()
    assert copy.with_suffix(".json").is_file()


def test_a_name_already_in_the_library_skips_the_copy_and_says_so(site):
    base, workbench, root = site
    library = root.parent / "assets"
    name = f"{workbench.folder.name}-{workbench.folder.name}"
    claimed = library / "sheets" / (name + ".png")
    claimed.parent.mkdir(parents=True)
    claimed.write_bytes(b"someone else's")

    status, _ = post(base + "/settings", {"library_path": str(library)})
    assert status == 200
    # The save itself is not refused: the project's own output is written.
    status, payload = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    assert payload["library_copy"] is None
    assert "already in the library" in payload["note"]
    assert claimed.read_bytes() == b"someone else's"

    # The entry points at the project's own copy, as it always did.
    _, _, body = get(base + "/gallery.json")
    entry = json.loads(body)["entries"][0]
    assert entry["file"] == payload["output"]


def test_without_a_library_a_save_behaves_exactly_as_before(site):
    base, _, _ = site

    status, payload = post(base + "/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200

    assert payload["library_copy"] is None
    assert payload["note"] is None


def test_a_bad_animate_knob_is_a_400_not_a_crash(site):
    base, _, _ = site
    status, payload = post(base + "/animate/plan", {"format": "avi"})
    assert status == 400
    assert "format must be one of" in payload["error"]


@pytest.fixture()
def empty_site(tmp_path):
    server = workbench_server(
        projects_path=tmp_path / "config" / "projects.json",
        gallery_path=tmp_path / "config" / "library.json",
        settings_path=tmp_path / "config" / "settings.json",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}", tmp_path
    server.shutdown()
    server.server_close()
    thread.join(timeout=10)


def test_browse_lists_subdirectories(empty_site):
    base, tmp_path = empty_site
    (tmp_path / "alpha").mkdir()
    (tmp_path / "beta").mkdir()
    (tmp_path / "not-a-dir.txt").write_text("x")

    status, _, body = get(base + f"/browse?path={quote(str(tmp_path))}")
    payload = json.loads(body)

    assert status == 200
    assert [e["name"] for e in payload["entries"]] == ["alpha", "beta"]
    assert payload["path"] == str(tmp_path.resolve())


def test_browse_with_no_path_returns_something(empty_site):
    base, _ = empty_site
    status, _, body = get(base + "/browse")
    payload = json.loads(body)
    assert status == 200
    assert "entries" in payload


def test_browse_a_missing_path_is_a_404(empty_site):
    base, tmp_path = empty_site
    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + f"/browse?path={quote(str(tmp_path / 'nope'))}")
    assert exc.value.code == 404


def test_browse_lists_videos_alongside_folders(empty_site, video):
    base, _ = empty_site
    status, _, body = get(base + f"/browse?path={quote(str(video.parent))}")
    payload = json.loads(body)

    assert status == 200
    entry = next(e for e in payload["entries"] if e["name"] == video.name)
    assert entry["kind"] == "video"
    assert entry["path"] == str(video)


def test_extracting_a_video_writes_frames_and_a_manifest(empty_site, video, tmp_path):
    base, _ = empty_site
    output = tmp_path / "extracted"

    status, payload = post(
        base + "/extract", {"video": str(video), "output": str(output)}
    )

    assert status == 200
    assert payload["output"] == str(output)
    assert payload["frames_extracted"] == VIDEO_FRAMES
    assert (output / "manifest.json").is_file()
    assert len(list(output.glob("*.png"))) == VIDEO_FRAMES


def test_extracting_respects_max_frames(empty_site, video, tmp_path):
    base, _ = empty_site
    output = tmp_path / "trimmed"

    status, payload = post(
        base + "/extract",
        {"video": str(video), "output": str(output), "max_frames": 3},
    )

    assert status == 200
    assert payload["frames_extracted"] == 3


def test_extracting_into_a_nonempty_dir_is_refused_without_force(
    empty_site, video, tmp_path
):
    base, _ = empty_site
    output = tmp_path / "busy"
    output.mkdir()
    (output / "keep.txt").write_text("mine")

    status, payload = post(
        base + "/extract", {"video": str(video), "output": str(output)}
    )
    assert status == 409
    assert "not empty" in payload["error"]

    status, payload = post(
        base + "/extract",
        {"video": str(video), "output": str(output), "force": True},
    )
    assert status == 200


def test_extracting_a_missing_video_is_a_400(empty_site, tmp_path):
    base, _ = empty_site
    status, payload = post(base + "/extract", {"video": str(tmp_path / "nope.mp4")})
    assert status == 400
    assert "no such file" in payload["error"]


def test_extracted_frames_feed_straight_into_a_project(empty_site, video, tmp_path):
    base, _ = empty_site
    output = tmp_path / "pipeline"

    status, extracted = post(
        base + "/extract", {"video": str(video), "output": str(output)}
    )
    assert status == 200

    status, entry = post(base + "/projects/add", {"path": extracted["output"]})
    assert status == 200

    status, state = post(base + "/projects/open", {"id": entry["id"]})
    assert status == 200
    assert state["stages"]["pick"]["count"] == VIDEO_FRAMES


def test_routes_needing_a_folder_answer_409_when_none_is_open(empty_site):
    base, _ = empty_site
    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/state.json")
    assert exc.value.code == 409

    status, payload = post(base + "/pick/group", {})
    assert status == 409
    assert "no folder open" in payload["error"]


def test_a_folder_is_only_scanned_when_opened_not_when_added(empty_site, frames):
    base, _ = empty_site

    status, entry = post(base + "/projects/add", {"path": str(frames)})
    assert status == 200
    assert entry["path"] == str(frames)

    _, _, body = get(base + "/projects.json")
    payload = json.loads(body)
    assert payload["entries"][0]["id"] == entry["id"]
    assert payload["entries"][0]["is_open"] is False

    # Not scanned yet -- /state.json still has nothing open.
    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/state.json")
    assert exc.value.code == 409

    status, state = post(base + "/projects/open", {"id": entry["id"]})
    assert status == 200
    assert state["input"] == str(frames)

    status, _, body = get(base + "/state.json")
    assert status == 200
    assert json.loads(body)["input"] == str(frames)

    _, _, body = get(base + "/projects.json")
    reopened = json.loads(body)["entries"][0]
    assert reopened["is_open"] is True
    assert reopened["is_active"] is True
    assert reopened["last_opened"] is not None


def test_reopening_an_open_folder_reuses_the_scan(empty_site, frames):
    base, _ = empty_site
    _, entry = post(base + "/projects/add", {"path": str(frames)})
    post(base + "/projects/open", {"id": entry["id"]})
    status, state = post(base + "/projects/open", {"id": entry["id"]})
    assert status == 200
    assert state["input"] == str(frames)


def test_opening_an_unknown_id_is_a_404(empty_site):
    base, _ = empty_site
    status, payload = post(base + "/projects/open", {"id": "nope"})
    assert status == 404


def test_removing_a_project_entry_closes_it_if_open(empty_site, frames):
    base, _ = empty_site
    _, entry = post(base + "/projects/add", {"path": str(frames)})
    post(base + "/projects/open", {"id": entry["id"]})

    status, _ = post(base + "/projects/remove", {"id": entry["id"]})
    assert status == 200

    _, _, body = get(base + "/projects.json")
    assert json.loads(body)["entries"] == []

    with pytest.raises(urllib.error.HTTPError) as exc:
        get(base + "/state.json")
    assert exc.value.code == 409


def test_adding_a_nonexistent_folder_is_refused(empty_site, tmp_path):
    base, _ = empty_site
    status, payload = post(base + "/projects/add", {"path": str(tmp_path / "nope")})
    assert status == 400
    assert "no such directory" in payload["error"]


def test_quitting_stops_the_server(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    server = workbench_server(
        workbench,
        projects_path=tmp_path / "config" / "projects.json",
        gallery_path=tmp_path / "config" / "library.json",
        settings_path=tmp_path / "config" / "settings.json",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    try:
        status, _ = post(base + "/quit", {})
        assert status == 200
        thread.join(timeout=10)
        assert not thread.is_alive()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


def test_the_command_serves_saves_and_quits(frames, tmp_path):
    output = tmp_path / "by-hand"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "sprite_workbench",
            str(frames),
            "--no-browser",
            "--port",
            "31289",
            "-o",
            str(output),
        ],
        cwd=tmp_path,
        env={**os.environ, "SPRITE_WORKBENCH_HOME": str(tmp_path / "wb-home")},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    url = None
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        line = process.stderr.readline()
        if "http://" in line:
            url = line.split("at ")[1].split()[0]
            break
        if not line:
            break
    assert url is not None

    try:
        _, _, body = get(url.split("?")[0] + "/state.json")
        assert json.loads(body)["stages"]["pick"]["count"] == RUNS * PER_RUN

        status, payload = post(url.split("?")[0] + "/pick/save", {"indices": [0]})
        assert status == 200
        assert payload["written"] == 1
    finally:
        if url is not None:
            post(url.split("?")[0] + "/quit", {})
        try:
            process.wait(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()

    assert process.returncode == 0
    stderr = process.stderr.read()
    assert "written to" in stderr
    assert (output / "picked" / frames.name).is_dir()


# ---- progress: what a watched request says while it runs ------------------

EMPTY_PROGRESS = {"label": None, "done": 0, "total": None}


def progress_of(base: str, watch: str) -> dict:
    _, _, body = get(base + f"/progress/{watch}")
    return json.loads(body)


def test_an_unwatched_id_has_no_progress(empty_site):
    base, _ = empty_site
    assert progress_of(base, "nobody") == EMPTY_PROGRESS


def test_a_watched_open_reports_measured_of_total_while_it_runs(
    empty_site, frames, monkeypatch
):
    import sprite_workbench.services.registry as registry_module

    base, _ = empty_site
    _, entry = post(base + "/projects/add", {"path": str(frames)})

    # Hold the scan open at a known count so the poll is not a race.
    real = registry_module.Workbench
    reported = threading.Event()
    release = threading.Event()

    def held(folder, **kwargs):
        kwargs["on_progress"](3, 1)  # (measured, runs), as the pick stage says it
        reported.set()
        assert release.wait(10)
        return real(folder, **kwargs)

    monkeypatch.setattr(registry_module, "Workbench", held)

    result: dict = {}

    def open_it():
        result["answer"] = post(
            base + "/projects/open", {"id": entry["id"]}, headers={"X-Progress-Id": "w1"}
        )

    thread = threading.Thread(target=open_it)
    thread.start()
    assert reported.wait(10)
    assert progress_of(base, "w1") == {
        "label": "measuring frames",
        "done": 3,
        "total": RUNS * PER_RUN,
    }
    release.set()
    thread.join(10)

    status, state = result["answer"]
    assert status == 200
    assert state["input"] == str(frames)
    # The entry lives only as long as its request.
    assert progress_of(base, "w1") == EMPTY_PROGRESS


def test_a_watched_extract_counts_frames_kept_with_no_total(
    empty_site, video, tmp_path, monkeypatch
):
    import sprite_workbench.services.extraction as extraction_module

    base, _ = empty_site
    real = extraction_module.write_frames
    reported = threading.Event()
    release = threading.Event()

    def held(path, output, **kwargs):
        kwargs["on_progress"](5, 4)  # (decoded, kept), as frame-extractor says it
        reported.set()
        assert release.wait(10)
        return real(path, output, **kwargs)

    monkeypatch.setattr(extraction_module, "write_frames", held)

    result: dict = {}

    def extract_it():
        result["answer"] = post(
            base + "/extract",
            {"video": str(video), "output": str(tmp_path / "watched")},
            headers={"X-Progress-Id": "w2"},
        )

    thread = threading.Thread(target=extract_it)
    thread.start()
    assert reported.wait(10)
    assert progress_of(base, "w2") == {"label": "decoding video", "done": 4, "total": None}
    release.set()
    thread.join(10)

    status, extracted = result["answer"]
    assert status == 200
    assert extracted["frames_extracted"] == VIDEO_FRAMES
    assert progress_of(base, "w2") == EMPTY_PROGRESS


def test_the_registry_reports_only_the_first_open(frames, tmp_path):
    from sprite_workbench.services.registry import Registry

    registry = Registry(tmp_path / "projects.json")
    entry = registry.add(frames)

    heard: list[tuple[int, int]] = []
    registry.open(entry["id"], on_progress=lambda done, total: heard.append((done, total)))
    assert heard, "the first open measures every frame and says so"
    assert heard[-1] == (RUNS * PER_RUN, RUNS * PER_RUN)
    assert all(total == RUNS * PER_RUN for _, total in heard)

    again: list[tuple[int, int]] = []
    registry.open(entry["id"], on_progress=lambda done, total: again.append((done, total)))
    assert again == [], "a folder already open is handed back with nothing to report"
