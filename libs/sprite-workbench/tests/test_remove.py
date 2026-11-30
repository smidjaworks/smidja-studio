"""Frames taken out of a set (remove.py): the next version without them, the hand work and the
anchors of the frames kept carried over by name (so by their new positions), and the refusals."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_edit import FRAMES, SIZE, data_url, drawn

from sprite_workbench import SaveFlow, Workbench, anchors, create_app
from sprite_workbench.outputs import images_in
from sprite_workbench.refusals import Invalid
from sprite_workbench.remove import remove_frames


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "walk"
    folder.mkdir()
    for index in range(FRAMES):
        drawn(index).save(folder / f"frame_{index:06d}.png")
    return folder


@pytest.fixture()
def workbench(frames: Path, tmp_path: Path) -> Workbench:
    return Workbench(frames, output_root=tmp_path / "out")


def erased() -> str:
    """A mask that takes the whole top-left quarter away."""
    mask = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    mask.paste((255, 255, 255, 0), (0, 0, SIZE // 2, SIZE // 2))
    return data_url(mask)


def stems(workbench: Workbench) -> list[str]:
    return [path.stem for path in workbench.edit.paths]


def test_the_next_version_is_edits_frames_without_the_ones_removed(workbench):
    removed = remove_frames(workbench, [1])

    assert removed["version"]["n"] == 2 and removed["count"] == 3 and removed["removed"] == 1
    assert removed["version"]["by"] == "remove" and removed["version"]["mark"] == "remove"
    assert removed["version"]["what"] == "removed frame 2" and removed["version"]["base"] == 1
    assert [v["n"] for v in removed["made"]] == [2]
    # Every stage reads it; edit works on it.
    held = workbench.versions.as_dict()
    assert held["current"] == 2 and held["edit_base"] == 2
    assert stems(workbench) == ["frame_000000", "frame_000002", "frame_000003"]
    assert [p.name for p in images_in(workbench.pack.folder)] == [
        "frame_000000.png",
        "frame_000002.png",
        "frame_000003.png",
    ]
    # The set's own frames are never touched.
    assert len(images_in(workbench.folder)) == FRAMES


def test_the_hand_work_of_the_frames_kept_moves_up_with_them_and_the_removed_ones_goes(
    workbench,
):
    workbench.edit.keep_work({1: {"mask": erased()}, 2: {"mask": erased()}})

    remove_frames(workbench, [1])

    # Frame 3 (index 2) is frame 2 now, and keeps its work; frame 2's is gone.
    work = workbench.edit.work()
    assert list(work["frames"]) == [1]
    assert work["frames"][1]["layers"][0]["kind"] == "mask"
    assert work["set_aside"] == []
    kept = workbench.cutouts_folder() / ".edit"
    assert not (kept / "frame_000001.json").exists()
    assert (kept / "frame_000002.json").is_file()


def test_the_pages_anchors_are_kept_by_name_so_they_follow_their_frames(workbench):
    sent = {
        "points": ["hand"],
        "frames": {
            "0": {"pivot": [32, 40]},
            "1": {"pivot": [30, 40]},
            "2": {"hurtbox": [16, 16, 24, 24], "points": {"hand": [20, 20]}},
        },
    }

    removed = remove_frames(workbench, [1], anchors=sent)

    folder = workbench.versions.folder_of(removed["version"]["n"])
    written = json.loads((folder / anchors.FILE).read_text(encoding="utf-8"))
    assert set(written["frames"]) == {"frame_000000", "frame_000002"}
    assert written["frames"]["frame_000002"]["points"] == {"hand": [20, 20]}
    # Edit reads them back by name: frame_000002 is the second frame now.
    payload = workbench.edit.payload()
    assert payload["frames"][1]["name"] == "frame_000002.png"
    assert set(payload["anchors"]["frames"]) == {"frame_000000", "frame_000002"}


def test_saved_anchors_lose_only_the_removed_frames_marks(workbench):
    flow = SaveFlow()
    flow.edit(
        workbench,
        None,
        anchors={"points": [], "frames": {"0": {"pivot": [32, 40]}, "3": {"pivot": [30, 40]}}},
    )

    remove_frames(workbench, [0])

    beside = json.loads((workbench.cutouts_folder() / anchors.FILE).read_text(encoding="utf-8"))
    assert set(beside["frames"]) == {"frame_000003"}


def test_over_an_edit_save_the_kept_frames_are_cut_out_again_as_the_current(workbench):
    flow = SaveFlow()
    flow.edit(workbench, {2: {"mask": erased()}})  # v2, an edit save on v1
    assert workbench.versions.current == 2 and workbench.versions.edit_base == 1

    removed = remove_frames(workbench, [0, 1])

    # v3 the frames edit works on, v4 their cutouts with the hand work laid on: the current.
    assert [v["n"] for v in removed["made"]] == [3, 4]
    assert removed["made"][0]["by"] == "remove" and removed["made"][0]["detail"] == "frames 1, 2"
    assert removed["version"] == removed["made"][1] and removed["version"]["by"] == "edit"
    assert removed["version"]["what"] == "removed 2 frames" and removed["version"]["base"] == 3
    held = workbench.versions.as_dict()
    assert held["current"] == 4 and held["edit_base"] == 3
    cutouts = workbench.versions.folder_of(4)
    assert [p.stem for p in images_in(cutouts)] == ["frame_000002", "frame_000003"]
    # Frame 3's mask, now frame 1's, is in its cutout: the top-left quarter is clear.
    with Image.open(cutouts / "frame_000002.png") as opened:
        assert opened.convert("RGBA").getpixel((20, 20))[3] == 0
    # The work is kept with the version, as every edit save's is.
    assert (cutouts / ".edit" / "frame_000002.json").is_file()


def test_replace_forgets_the_version_current_before_unless_kept(workbench):
    flow = SaveFlow()
    flow.pick(workbench, [0, 1, 2])  # v2, a pick of v1
    flow.pick(workbench, [0, 1, 2, 3])  # v3, picked from v1 too

    removed = flow.remove_frames(workbench, [3], replace=True)

    assert removed["version"]["n"] == 4 and removed["replaced"] == {"n": 3, "kept": None}
    assert [v.n for v in workbench.versions.all()] == [4, 2, 1]
    plain = flow.remove_frames(workbench, [0])
    assert plain["version"]["n"] == 5 and plain["replaced"] is None


@pytest.mark.parametrize(
    ("indices", "code"),
    [
        ([], "frameset.nothing_to_remove"),
        ([4], "frameset.no_such_frame"),
        ([-1], "frameset.no_such_frame"),
        ([0, 1, 2, 3], "frameset.last_frame"),
        ([0, 1, 2, 3, 3], "frameset.last_frame"),
    ],
)
def test_a_removal_is_refused_for_no_frame_one_the_set_has_not_and_every_frame(
    workbench, indices, code
):
    with pytest.raises(Invalid) as refused:
        remove_frames(workbench, indices)

    assert refused.value.code == code
    assert not workbench.versions.exists()
    assert len(stems(workbench)) == FRAMES


def test_the_route_removes_and_refuses_with_codes(workbench):
    with TestClient(create_app(workbench)) as client:
        revision = workbench.state()["stages"]["edit"]["revision"]
        whole = client.post("/edit/remove", json={"indices": [0, 1, 2, 3], "revision": revision})
        stale = client.post("/edit/remove", json={"indices": [1], "revision": "other"})
        done = client.post("/edit/remove", json={"indices": [1], "revision": revision})

    assert whole.status_code == 400 and whole.json()["code"] == "frameset.last_frame"
    assert whole.json()["params"] == {"count": 4}
    assert stale.status_code == 409
    assert done.status_code == 200 and done.json()["version"]["n"] == 2
    assert done.json()["count"] == 3
