"""The workbench server: the page, every stage's endpoints, and the command."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from sprite_workbench.chain import Workbench
from sprite_workbench.server import workbench_server

from conftest import runs_of_frames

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


def post(url: str, payload: dict, timeout: float = 10) -> tuple[int, dict]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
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
    server = workbench_server(workbench)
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


def test_a_bad_animate_knob_is_a_400_not_a_crash(site):
    base, _, _ = site
    status, payload = post(base + "/animate/plan", {"format": "avi"})
    assert status == 400
    assert "format must be one of" in payload["error"]


def test_quitting_stops_the_server(frames, tmp_path):
    workbench = Workbench(frames, output_root=tmp_path / "out")
    server = workbench_server(workbench)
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
