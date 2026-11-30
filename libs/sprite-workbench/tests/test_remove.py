"""Frames taken out of a set (remove.py): the next version without them, the hand work and the
anchors of the frames kept carried over by name (so by their new positions), and the refusals."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_edit import FRAMES, SIZE, data_url, drawn

from sprite_packer import set_animations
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


def a_layer(**fields) -> dict:
    return {"id": "sword", "set": "walk", "to": "hand", "mode": "pin", **fields}


def keep_compose(workbench: Workbench, base: str, layers: list[dict]) -> Path:
    path = workbench.output_root / "compose" / f"{base}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "layers": layers}), encoding="utf-8")
    return path


def layers_of(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["layers"]


def test_a_compose_layer_of_the_sets_frames_follows_them_and_a_pin_on_one_gone_hides_it(
    workbench,
):
    # hero's layers play walk's frames: the whole set, 2-4 and 2 alone; frame 2 (index 1) goes.
    hero = keep_compose(
        workbench,
        "hero",
        [
            a_layer(start=2, pin={"0": 1, "1": 3, "2": None}),
            a_layer(id="shield", use=[1, 3], start=1, pin={"0": 0, "1": 2}),
            a_layer(id="spark", use=[1, 1]),
            a_layer(id="other", set="deer", use=[1, 2], start=1),
        ],
    )

    removed = remove_frames(workbench, [1])

    assert removed["compose"] == ["hero"]
    sword, shield, spark, other = layers_of(hero)
    # The whole set stays the whole set; frame 3 is now frame 2, frame 4 frame 3.
    assert "use" not in sword and sword["start"] == 1
    assert sword["pin"] == {"0": None, "1": 2, "2": None}
    # The window 2-4 loses its first frame: 3-4, now 2-3; its own counts follow.
    assert shield["use"] == [1, 2] and shield["start"] == 0
    assert shield["pin"] == {"0": None, "1": 1}
    # A window of the removed frame alone has nothing left: the layer stays, hidden.
    assert spark["visible"] is False and "use" not in spark
    # Another set's layer is not touched.
    assert other["use"] == [1, 2] and other["start"] == 1


def test_the_sets_own_compose_document_loses_the_keys_of_the_frames_gone(workbench):
    walk = keep_compose(
        workbench,
        "walk",
        [a_layer(set="sword-swing", frames={"frame_000001": {"dx": 3}, "frame_000002": {"dx": 4}})],
    )

    removed = remove_frames(workbench, [1])

    assert removed["compose"] == ["walk"]
    assert layers_of(walk)[0]["frames"] == {"frame_000002": {"dx": 4}}


def test_the_sheet_packed_again_keeps_each_animation_on_its_own_frames(workbench):
    sheet = workbench.sheet_output()
    workbench.pack.save({}, sheet)
    knobs = {
        "frames": [0, 1, 2, 3],
        "runs": [{"start": 1, "end": 2, "times": 2}],
        "holds": ["2=500", "0-1=250", "last=90"],
        "repeats": ["1=3"],
        "durations": "100,200,300,400",
    }
    set_animations(
        sheet.with_suffix(".json"),
        [
            {"name": "walk", "frames": [0, 1, 2, 3], "durations": [100, 200, 300, 400],
             "loop": 0, "knobs": knobs},
            {"name": "tail", "frames": [3], "durations": [400], "loop": 1},
            {"name": "two", "frames": [1], "durations": [200], "loop": 1},
        ],
    )  # fmt: skip

    remove_frames(workbench, [1])
    atlas = workbench.pack.save({}, sheet, force=True)

    walk, tail = atlas["animations"]
    # Frames 3 and 4 play as frames 2 and 3: nothing shifted by one, the removed one is out.
    assert (walk["frames"], walk["durations"]) == ([0, 1, 2], [100, 300, 400])
    assert walk["knobs"] == {
        "frames": [0, 1, 2],
        "runs": [{"start": 1, "end": 1, "times": 2}],
        "holds": ["1=500", "0=250", "last=90"],
        "repeats": [],
        "durations": "100,300,400",
    }
    assert (tail["name"], tail["frames"]) == ("tail", [2])
    # An animation of the removed frame alone has none left and goes, said by the save.
    assert atlas["animations_changed"] == ["walk", "two"]


def test_no_compose_document_is_written_when_none_uses_the_set(workbench):
    hero = keep_compose(workbench, "hero", [a_layer(set="deer")])
    before = hero.read_bytes()

    assert remove_frames(workbench, [1])["compose"] == []
    assert hero.read_bytes() == before
