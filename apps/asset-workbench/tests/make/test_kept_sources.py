"""A source picture that is not a render: a file from disk or a library picture is kept in the
project (`POST /generate/sources/keep`), chosen by its `ref:` id, and can be held in the gallery
too (`POST /generate/sources/to-gallery`)."""

import base64

from conftest import PNG_1x1, capture_comfy, get_json, post_json, render

from make.test_source_images import _img2img

DATA = base64.b64encode(PNG_1x1).decode()


def _keep(workbench, name="fox-run.png", data=DATA):
    return post_json(
        workbench.base, "/generate/sources/keep", {"upload": {"name": name, "data": data}}
    )


def test_a_file_from_disk_is_kept_in_the_project_once_and_answers_its_source_id(workbench):
    status, kept = _keep(workbench)

    assert status == 200, kept
    assert (
        kept["id"].startswith("ref:") and kept["label"] == "fox-run.png" and kept["from"] == "disk"
    )
    assert (workbench.project / kept["file"]).read_bytes() == PNG_1x1
    assert _keep(workbench, name="again.png")[1]["id"] == kept["id"]


def test_what_is_not_one_picture_is_refused(workbench):
    cases = [
        ({}, "choose one picture"),
        ({"upload": {"name": "a.png", "data": DATA}, "library_id": "x"}, "choose one picture"),
        ({"upload": {"name": "a.png", "data": "not base64!"}}, "could not be read"),
        (
            {"upload": {"name": "notes.png", "data": base64.b64encode(b"hello").decode()}},
            "notes.png is not a picture",
        ),
    ]
    for body, said in cases:
        status, data = post_json(workbench.base, "/generate/sources/keep", body)
        assert status == 400 and said in data["message"], (body, data)
    assert post_json(workbench.base, "/generate/sources/keep", {"library_id": "nope"})[0] == 404


def test_a_library_picture_is_kept_by_its_entry(workbench):
    image = render(workbench, count=1)[0]
    post_json(workbench.base, "/gallery/keep", {"id": image["id"], "keep": True})
    assert post_json(workbench.base, "/gallery/save", {})[0] == 200
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    status, kept = post_json(workbench.base, "/generate/sources/keep", {"library_id": entry["id"]})

    assert status == 200, kept
    assert kept["from"] == "library" and kept["id"].startswith("ref:")


def test_a_kept_picture_is_uploaded_as_the_start_frame_of_every_prompt(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    kept = _keep(workbench)[1]
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": kept["id"]}}
    )

    assert status == 200 and not data["failed"], data
    client = clients[-1]
    assert len(client.uploads) == 1 and client.uploads[0][1] == PNG_1x1
    assert all(g["10"]["inputs"]["image"] == client.uploads[0][0] for g in client.graphs)


def test_a_kept_picture_added_to_the_gallery_is_held_once_by_its_name(workbench):
    kept = _keep(workbench)[1]

    status, answer = post_json(
        workbench.base, "/generate/sources/to-gallery", {"id": kept["id"], "label": "fox-run.png"}
    )
    again = post_json(
        workbench.base, "/generate/sources/to-gallery", {"id": kept["id"], "label": "fox-run.png"}
    )[1]

    assert status == 200, answer
    image = answer["image"]
    assert (
        image["imported"]
        and image["label"] == "fox-run.png"
        and image["seed"] is None
        and image["media"] == "image"
    )
    assert again["image"]["id"] == image["id"]
    held = get_json(workbench.base, "/generate/images.json")["images"]
    assert [i["id"] for i in held] == [image["id"]]
    assert post_json(workbench.base, "/generate/sources/to-gallery", {"id": "abc"})[0] == 400
    assert (
        post_json(workbench.base, "/generate/sources/to-gallery", {"id": "ref:gone.png"})[0] == 404
    )
