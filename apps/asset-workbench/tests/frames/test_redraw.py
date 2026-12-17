"""Edit's *with AI*: the frames sent as edit shows them, and the chosen renders saved as the set's
next version, in the places of their frames."""

from conftest import get_json, post_json, render
from make.test_render_queue import _ended
from make.test_source_images import _img2img


def _set(workbench, count=3):
    ids = [image["id"] for image in render(workbench)[:count]]
    body = {"render_ids": ids, "name": "deer-walk"}
    status, built = post_json(workbench.base, "/build/frames/build", body)
    assert status == 200, built


def _revision(workbench):
    return get_json(workbench.base, "/build/state.json")["stages"]["edit"]["revision"]


def _redraw(workbench, tmp_path, frames):
    status, shown = post_json(
        workbench.base,
        "/build/frames/shown",
        {"indices": frames, "revision": _revision(workbench)},
    )
    assert status == 200, shown
    body = {
        "workflow": _img2img(workbench, tmp_path),
        "set": "deer-walk",
        "frames": frames,
        "shown": shown["pictures"],
        "instruction": "a red scarf",
    }
    status, asked = post_json(workbench.base, "/renders", {"kind": "edit", "body": body})
    assert status == 200, asked
    done = _ended(workbench, asked["render"]["id"])
    assert done["state"] == "done", done
    return shown["pictures"], done["result"]["run_image_ids"]


def test_the_frames_are_sent_as_shown_and_the_chosen_one_is_the_next_version(workbench, tmp_path):
    _set(workbench)
    pictures, made = _redraw(workbench, tmp_path, [2, 1])
    assert len(pictures) == 2 and all(picture.startswith("ref:") for picture in pictures)
    held = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert [held[i]["edit"]["frame"] for i in made] == [2, 1]
    frames = get_json(workbench.base, "/build/edit/frames.json")["frames"]

    status, built = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "redraw", "redraw": {"1": made[1]}, "revision": _revision(workbench)},
    )

    assert status == 200, built
    assert (built["version"]["n"], built["version"]["mark"]) == (2, "redraw")
    assert built["version"]["what"] == "redrawn · frame 2"
    after = get_json(workbench.base, "/build/edit/frames.json")["frames"]
    assert [f["name"] for f in after] == [f["name"].rsplit(".", 1)[0] + ".png" for f in frames]


def test_what_cannot_be_sent_or_used_is_refused(workbench, tmp_path):
    _set(workbench)
    base = workbench.base
    status, stale = post_json(base, "/build/frames/shown", {"indices": [0], "revision": "old"})
    assert status == 409, stale
    status, outside = post_json(base, "/build/frames/shown", {"indices": [9]})
    assert (status, outside["code"]) == (400, "redraw.no_frame")
    status, empty = post_json(base, "/build/frames/derive", {"op": "redraw", "redraw": {}})
    assert (status, empty["code"]) == (400, "redraw.nothing_chosen")
    status, none = post_json(base, "/build/frames/derive", {"op": "redraw"})
    assert (status, none["code"]) == (400, "edit.op_needs")

    body = {
        "workflow": _img2img(workbench, tmp_path),
        "set": "deer-walk",
        "frames": [0, 1],
        "shown": ["ref:only-one.png"],
        "instruction": "x",
    }
    status, short = post_json(base, "/renders", {"kind": "edit", "body": body})
    assert (status, short["code"]) == (400, "render.shown_mismatch")
