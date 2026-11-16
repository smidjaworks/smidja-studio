"""A render made from a picture of the library (kept as a source with `POST /generate/sources/keep`,
chosen by its `ref:` id) is linked in the history to where the picture came from: the render it was
kept from while this project holds it, else the library entry itself."""

from conftest import get_json, make_folder, post_json, render

from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.gallery_service import GalleryService
from make.test_frame_edit import _edit
from make.test_kept_sources import _keep
from make.test_source_images import _img2img


def _keep_source(workbench, library_id):
    status, kept = post_json(workbench.base, "/generate/sources/keep", {"library_id": library_id})
    assert status == 200, kept
    return kept["id"]


def _parents(workbench, render_id):
    history = get_json(workbench.base, f"/lineage.json?kind=render&id={render_id}")
    assert history["recorded"], history
    return [(p["role"], p["node"]["kind"], p["node"]["id"]) for p in history["item"]["parents"]]


def _library_picture(workbench):
    """A picture in the library that no render of this project is: made elsewhere, copied in."""
    (picture,) = make_folder(workbench.library, ["fox.png"])
    GalleryService(for_project(workbench.project)).append(
        [{"id": "fox", "file": str(picture), "label": "fox", "kind": "image"}]
    )
    return "fox"


def test_a_render_from_a_kept_render_of_this_project_is_linked_to_that_render(workbench, tmp_path):
    image = render(workbench, count=1)[0]
    assert (
        post_json(workbench.base, "/assets/state", {"ids": [image["id"]], "state": "kept"})[0]
        == 200
    )
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    source = _keep_source(workbench, entry["id"])
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    before = {i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]}

    status, made = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": source}}
    )

    assert status == 200 and not made["failed"], made
    new = [i["id"] for i in made["images"] if i["id"] not in before]
    assert new
    for render_id in new:
        assert _parents(workbench, render_id) == [("the character", "render", image["id"])]


def test_an_edit_of_a_library_picture_is_linked_to_its_entry(workbench, tmp_path):
    source = _keep_source(workbench, _library_picture(workbench))
    ref = _img2img(workbench, tmp_path)

    done = _edit(workbench, workflow=ref, images=[source], instruction="seen from behind")

    assert done["state"] == "done", done
    (made,) = done["result"]["run_image_ids"]
    assert _parents(workbench, made) == [("the character", "library", "fox")]
    parent = get_json(workbench.base, f"/lineage.json?kind=render&id={made}")["item"]["parents"][0]
    assert parent["node"]["label"] == "fox" and parent["node"]["state"] == "held"
    assert parent["node"]["thumb"]
    # The entry's own history shows what was made from it.
    entry = get_json(workbench.base, "/lineage.json?kind=library&id=fox")["item"]
    assert [c["node"]["id"] for c in entry["children"]] == [made]


def test_a_file_from_disk_links_to_nothing(workbench, tmp_path):
    source = _keep(workbench)[1]["id"]
    ref = _img2img(workbench, tmp_path)

    done = _edit(workbench, workflow=ref, images=[source], instruction="seen from behind")

    (made,) = done["result"]["run_image_ids"]
    assert get_json(workbench.base, f"/lineage.json?kind=render&id={made}")["recorded"] is False
