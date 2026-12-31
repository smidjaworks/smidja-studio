"""The assets: renders and kept files in one place, by review state (services/assets.py)."""

import base64
import io
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import pytest
from conftest import get_json, post_json, put_json, render
from PIL import Image

from asset_workbench.catalog import library_query
from asset_workbench.catalog.repository import LibraryRepository
from asset_workbench.catalog.repository.library_search import LibrarySearch
from asset_workbench.features.make.backgrounds import BackgroundCheck
from asset_workbench.features.make.render_queue import RenderQueue
from asset_workbench.projectdir import project_file
from asset_workbench.services import saves
from asset_workbench.services.catalog_database import CatalogDatabase
from asset_workbench.services.gallery_service import GalleryService


def assets(workbench, q="", **page):
    path = "/assets.json?" + urllib.parse.urlencode({"q": q, "rows": "full", **page})
    return get_json(workbench.base, path)


def counts(workbench, q="", **asked):
    """The counts as ``{group: {value: count}}``."""
    path = "/assets/facets?" + urllib.parse.urlencode({"q": q, **asked})
    answer = get_json(workbench.base, path)
    return {
        group: {one["value"]: one["count"] for one in said["items"]}
        for group, said in answer["groups"].items()
    }


def ids_of(answer):
    return [e["id"] for e in answer["entries"]]


def state(workbench, ids, to, **kw):
    status, answer = post_json(workbench.base, "/assets/state", {"ids": ids, "state": to}, **kw)
    assert status == 200, answer
    return answer


# ---- the migration: renders become to review, kept.json is kept ----------------------------


def test_every_render_is_an_asset_to_review_with_its_id_and_where_it_was_made(workbench):
    images = render(workbench, count=3)

    found = assets(workbench, "state:review")

    assert sorted(ids_of(found)) == sorted(i["id"] for i in images)
    row = next(e for e in found["entries"] if e["id"] == images[0]["id"])
    assert row["state"] == "to_review" and row["render_id"] == images[0]["id"]
    assert row["tab"] == "1" and row["run"].startswith("run-")
    assert row["exists"] is True and row["project_path"] == str(workbench.project.resolve())
    assert get_json(workbench.base, "/library.json")["entries"] == []  # the library is kept only


def test_a_render_keeps_its_prompt_row_waiting_and_once_kept(workbench):
    images = render(workbench, count=2)
    by_id = {i["id"]: i["prompt_index"] for i in images}

    waiting = assets(workbench, "state:review")["entries"]
    state(workbench, [images[1]["id"]], "kept")
    kept = assets(workbench, "state:kept")["entries"]

    assert {e["id"]: e["prompt_index"] for e in waiting} == by_id  # "by prompt" lays them out
    assert kept[0]["prompt_index"] == by_id[images[1]["id"]]


def test_a_library_entry_from_before_is_kept_and_its_render_is_not_to_review(workbench):
    images = render(workbench, count=2)
    # What saving did before the assets: an entry pointing at the render, made outside them.
    status, kept = post_json(workbench.base, "/library/keep", {"render_ids": [images[0]["id"]]})
    assert status == 200

    facets = counts(workbench, of="states")

    assert facets["states"] == {"to_review": len(images) - 1, "kept": 1, "dropped": 0}
    assert ids_of(assets(workbench, "state:kept")) == kept["ids"]


def test_a_boards_own_picture_is_kept_once_and_a_body_naming_nothing_is_refused(workbench):
    out = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 80, 40)).save(out, "PNG")
    upload = {"name": "fox.png", "data": base64.b64encode(out.getvalue()).decode()}
    _, made = post_json(workbench.base, "/board/picture", {"upload": upload})
    name = made["source"]["ref"]

    status, kept = post_json(workbench.base, "/library/keep", {"board_pictures": [name]})
    _, again = post_json(workbench.base, "/library/keep", {"board_pictures": [name]})

    assert status == 200 and len(kept["ids"]) == 1 and again["ids"] == kept["ids"]
    assert ids_of(assets(workbench, "state:kept")) == kept["ids"]
    status, refused = post_json(workbench.base, "/library/keep", {})
    assert status == 400 and refused["code"]
    status, refused = post_json(workbench.base, "/library/keep", {"board_pictures": ["no.png"]})
    assert (status, refused["code"]) == (404, "board.picture.missing")


def test_a_frame_of_a_set_is_kept_in_the_library_once(workbench, tmp_path):
    folder = tmp_path / "walk"
    folder.mkdir()
    for n in range(2):
        Image.new("RGBA", (8, 8), (40 * n, 90, 200, 255)).save(folder / f"walk_{n}.png")
    post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": "walk"},
    )

    status, kept = post_json(
        workbench.base, "/library/keep", {"frames": [{"set": "walk", "index": 1}]}
    )
    _, again = post_json(workbench.base, "/library/keep", {"frames": [{"set": "walk", "index": 1}]})

    assert status == 200 and len(kept["ids"]) == 1 and again["ids"] == kept["ids"]
    assert ids_of(assets(workbench, "state:kept")) == kept["ids"]
    status, refused = post_json(
        workbench.base, "/library/keep", {"frames": [{"set": "walk", "index": 2}]}
    )
    assert (status, refused["code"]) == (400, "render.no_such_frame")
    status, refused = post_json(
        workbench.base, "/library/keep", {"frames": [{"set": "none", "index": 0}]}
    )
    assert (status, refused["code"]) == (404, "frameset.missing")
    # A frame's picture is read by the set's name alone: the open game's set.
    with urllib.request.urlopen(
        f"{workbench.base}/catalog/frameset/thumb?name=walk&index=1"
    ) as got:
        assert got.status == 200 and got.headers["content-type"].startswith("image/")


def _kept_colour(workbench, frame) -> tuple[int, ...]:
    """The colour of the frame ``frame`` names, as it is kept in the library."""
    status, kept = post_json(workbench.base, "/library/keep", {"frames": [frame]})
    assert status == 200, kept
    entries = get_json(workbench.base, "/library.json")["entries"]
    entry = next(e for e in entries if e["id"] == kept["ids"][0])
    with urllib.request.urlopen(f"{workbench.base}/library/image/{entry['id']}") as got:
        return Image.open(io.BytesIO(got.read())).convert("RGB").getpixel((4, 4))


def test_a_frame_kept_is_the_current_version_s_or_the_version_s_named(workbench, tmp_path):
    folder = tmp_path / "walk"
    folder.mkdir()
    for n in range(3):
        Image.new("RGB", (8, 8), (40 * n, 90, 200)).save(folder / f"walk_{n}.png")
    post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": "walk"},
    )
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})[0] == 200

    assert _kept_colour(workbench, {"set": "walk", "index": 1}) == (80, 90, 200)
    assert _kept_colour(workbench, {"set": "walk", "index": 1, "version": 1}) == (40, 90, 200)
    for frame, code in (
        ({"set": "walk", "index": 2}, (400, "render.no_such_frame")),
        ({"set": "walk", "index": 0, "version": 9}, (404, "versions.no_version")),
    ):
        status, refused = post_json(workbench.base, "/library/keep", {"frames": [frame]})
        assert (status, refused["code"]) == code


def test_a_deleted_render_takes_its_waiting_asset_with_it(workbench):
    images = render(workbench, count=2)
    assets(workbench)
    post_json(workbench.base, "/generate/delete", {"ids": [images[0]["id"]]})

    assert sorted(ids_of(assets(workbench))) == sorted(i["id"] for i in images[1:])


# ---- states ---------------------------------------------------------------------------------


def test_keep_is_saved_drop_keeps_the_file_and_to_review_undoes_it(workbench):
    images = render(workbench, count=3)
    a, b, *rest = (i["id"] for i in images)

    kept = state(workbench, [a], "kept")
    dropped = state(workbench, [b], "dropped")

    assert kept["changed"] == [a] and dropped["changed"] == [b]
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    assert entry["id"] == a and Path(entry["file"]).parent == workbench.library
    assert Path(images[1]["file"]).is_file()  # dropping touches no file
    assert ids_of(assets(workbench, "state:dropped")) == [b]
    state(workbench, [b], "to_review")
    assert sorted(ids_of(assets(workbench, "state:review"))) == sorted([b, *rest])
    events = get_json(workbench.base, "/events.json")["events"]
    assert events[0]["kind"] == "kept" and events[0]["count"] == 1


def test_a_render_that_could_not_be_copied_stays_to_review_and_is_kept_when_asked_again(
    workbench, monkeypatch
):
    first, lost, last = [image["id"] for image in render(workbench, count=3)][:3]
    land = saves._land
    left = [first, lost, last]

    def full_once(source, destination):
        if left.pop(0) == lost:
            raise OSError("no space left on device")
        return land(source, destination)

    monkeypatch.setattr(saves, "_land", full_once)
    answer = state(workbench, [first, lost, last], "kept")

    assert sorted(answer["changed"]) == sorted([first, last]) and answer["failed"] == [lost]
    assert "no space left" in answer["notes"][0]
    assert lost in ids_of(assets(workbench, "state:review"))

    monkeypatch.setattr(saves, "_land", land)
    again = state(workbench, [lost], "kept")

    assert again["changed"] == [lost] and again["failed"] == []
    row = next(e for e in assets(workbench, "state:kept")["entries"] if e["id"] == lost)
    assert Path(row["file"]).parent == workbench.library


def test_keeping_twice_changes_nothing_and_an_unknown_id_changes_nothing(workbench):
    images = render(workbench, count=2)
    state(workbench, [images[0]["id"]], "kept")

    assert state(workbench, [images[0]["id"]], "kept")["changed"] == []
    status, refused = post_json(
        workbench.base, "/assets/state", {"ids": [images[1]["id"], "nope"], "state": "kept"}
    )
    assert status == 404 and refused["code"] == "library.missing"
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_a_kept_asset_sent_back_to_review_is_kept_again_without_a_second_copy(workbench):
    image = render(workbench, count=1)[0]
    state(workbench, [image["id"]], "kept")
    state(workbench, [image["id"]], "to_review")

    assert state(workbench, [image["id"]], "kept")["changed"] == [image["id"]]
    assert len(list(workbench.library.iterdir())) == 1
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_an_asset_kept_once_outlives_its_render_with_its_copy_and_its_catalog_link(workbench):
    image = render(workbench, count=1)[0]
    a = image["id"]
    state(workbench, [a], "kept")
    copy = Path(get_json(workbench.base, "/library.json")["entries"][0]["file"])
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "library_ids": [a]}
    )
    state(workbench, [a], "dropped")

    # The render goes in generate: the dropped asset still holds the library's copy.
    post_json(workbench.base, "/generate/delete", {"ids": [a]})

    (row,) = assets(workbench, "state:dropped")["entries"]
    assert row["id"] == a and Path(row["file"]) == copy and row["exists"] is True
    assert post_json(workbench.base, "/assets/uses", {"ids": [a]})[1]["catalog"] == 1
    # It can be kept again, and removing it for good still says who uses it first.
    assert state(workbench, [a], "kept")["changed"] == [a]


def test_the_auto_tag_rules_tag_what_is_kept(workbench):
    post_json(
        workbench.base,
        "/catalog/tag-rules/save",
        {"field": "prompt", "value": "sprite", "tag": "sprite"},
    )
    image = render(workbench, count=1)[0]
    state(workbench, [image["id"]], "kept")

    assert get_json(workbench.base, "/library.json")["entries"][0]["tags"] == ["sprite"]


def test_marking_an_asset_to_review_marks_its_render_too(workbench):
    image = render(workbench, count=1)[0]
    assets(workbench)

    status, marked = post_json(
        workbench.base, "/assets/mark", {"ids": [image["id"]], "starred": True, "add_tags": ["X"]}
    )

    assert status == 200 and marked["items"][0]["tags"] == ["x"]
    held = get_json(workbench.base, "/generate/images.json")["images"][0]
    assert held["starred"] is True and held["tags"] == ["x"]
    assert assets(workbench, "starred:yes tag:x")["total"] == 1


def test_removing_for_good_deletes_a_render_and_forgets_a_kept_file(workbench):
    images = render(workbench, count=2)
    a, b = images[0]["id"], images[1]["id"]
    state(workbench, [b], "kept")
    copy = Path(get_json(workbench.base, "/library.json")["entries"][0]["file"])

    status, removed = post_json(workbench.base, "/assets/remove", {"ids": [a, b]})

    assert status == 200 and removed["removed"] == sorted([a, b])
    assert not Path(images[0]["file"]).exists() and not Path(images[1]["file"]).exists()
    assert copy.is_file()  # the library's copy stays, as the library's remove left it
    assert assets(workbench)["total"] == len(images) - 2


def test_the_facets_count_states_tabs_runs_and_pipelines(workbench):
    images = render(workbench, count=3)
    state(workbench, [images[0]["id"]], "dropped")

    answer = get_json(workbench.base, "/assets/facets?q=" + urllib.parse.quote("state:review"))
    facets = counts(workbench, "state:review")

    n = len(images) - 1
    assert facets["states"] == {"to_review": n, "kept": 0, "dropped": 1}
    assert answer["count"] == n and facets["tabs"] == {"1": n}
    assert facets["pipelines"] == {"flux.json": n}
    (run,) = answer["groups"]["runs"]["items"]
    assert (run["tab"], run["count"]) == ("1", n) and run["newest"]


# ---- the search's terms ---------------------------------------------------------------------


@pytest.fixture
def rows(tmp_path):
    """Six rows in every state, each with what one term reads."""
    db = CatalogDatabase(tmp_path / "catalog.sqlite3")

    def file(name, data=b"\x89PNG"):
        path = tmp_path / name
        path.write_bytes(data)
        return str(path)

    GalleryService(db).append(
        [
            {
                "id": "sq",
                "file": file("sq.png"),
                "state": "to_review",
                "tab": "1",
                "run": "run-20261030-080000",
                "seed": 42,
                "params": {"workflow": "flux.json", "width": 512, "height": 512},
                "file_size": 3 * 1024 * 1024,
                "created": "2026-10-30T07:00:00+00:00",
            },
            {
                "id": "tall",
                "file": file("tall.png"),
                "state": "to_review",
                "tab": "2",
                "run": "run-20261031-090000",
                "seed": 50,
                "params": {"workflow": "Qwen-Image_00008_.json"},
                "width": 300,
                "height": 900,
                "file_size": 200 * 1024,
                "created": "2026-10-31T08:00:00+00:00",
            },
            {
                "id": "wide",
                "file": file("wide.png"),
                "kind": "sheet",
                "width": 2048,
                "height": 512,
                "created": "2026-10-01T10:00:00",
            },
            {"id": "drop", "file": file("drop.png"), "state": "dropped", "seed": 7},
            {"id": "gone", "file": str(tmp_path / "gone.png"), "state": "dropped"},
            {"id": "old", "file": file("old.png")},
        ]
    )
    yield db
    db.close()


TODAY = date(2026, 10, 31)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("", ["sq", "tall", "wide", "drop", "gone", "old"]),
        ("state:review", ["sq", "tall"]),
        ('state:"to review" state:dropped', ["sq", "tall", "drop", "gone"]),
        ("state:kept", ["wide", "old"]),
        ("state:all", ["sq", "tall", "wide", "drop", "gone", "old"]),
        ("pipeline:flux", ["sq"]),
        ("pipeline:qwen", ["tall"]),
        ("-pipeline:flux state:review", ["tall"]),
        ("tab:2", ["tall"]),
        ("run:run-20261030-080000", ["sq"]),
        ("seed:42", ["sq"]),
        ("seed:40..60", ["sq", "tall"]),
        ("seed:many", []),  # not a seed: nothing fits
        ("date:2026-10-30", ["sq"]),
        ("date:2026-10-01..2026-10-30", ["sq", "wide"]),
        ("date:10-31", ["tall"]),
        ("size:square", ["sq"]),
        ("size:tall", ["tall"]),
        ("size:wide", ["wide"]),
        ("size:>=900", ["tall", "wide"]),
        ("w:>=512", ["sq", "wide"]),
        ("h:<600", ["sq", "wide"]),
        ("bytes:>2mb", ["sq"]),
        ("bytes:<500kb", ["tall"]),
    ],
)
def test_each_term_keeps_what_fits(rows, text, expected):
    q = library_query.parse(text, today=TODAY)
    with rows.reading() as session:
        found = LibrarySearch(LibraryRepository(session)).page(q, sort="kept", states=None)
    assert [e["id"] for e in found["entries"]] == expected


def test_the_terms_parse_into_what_they_ask():
    q = library_query.parse(
        "state:review -pipeline:flux seed:1..3 busy:yes date:week size:wide w:>=64 bytes:>1mb "
        "used:none from:Ab12 like:cd34 character:mira tab:2 run:run-1 job:rq-a,rq-b job:rq-c",
        today=TODAY,
    )
    assert [(t.key, t.values) for t in q.terms] == [
        ("state", ("to_review",)),
        ("pipeline", ("flux",)),
        ("seed", ((1, 3),)),
        ("busy", (True,)),
        ("date", (("2026-10-25", "2026-10-31"),)),
        ("size", ("wide",)),
        ("w", ((">=", 64.0),)),
        ("bytes", ((">", 1024.0**2),)),
        ("used", ("none",)),
        ("from", ("Ab12",)),
        ("like", ("cd34",)),
        ("character", ("mira",)),
        ("tab", ("2",)),
        ("run", ("run-1",)),
        ("job", ("rq-a", "rq-b", "rq-c")),
    ]
    assert [t.key for t in q.terms if t.negated] == ["pipeline"] and q.problems == []


def test_missing_and_busy_are_read_from_the_disk(workbench):
    images = render(workbench, count=2)
    Path(images[0]["file"]).unlink()

    assert ids_of(assets(workbench, "missing:yes")) == [images[0]["id"]]
    # The fake renders are one flat colour: none is busy. One whose file is gone is neither.
    assert assets(workbench, "busy:yes")["total"] == 0
    assert sorted(ids_of(assets(workbench, "busy:no"))) == sorted(i["id"] for i in images[1:])


def test_a_pictures_background_is_measured_once(workbench, monkeypatch):
    images = render(workbench, count=2)
    measured = []
    check = BackgroundCheck.check

    def counted(self, pictures):
        measured.extend(picture["id"] for picture in pictures)
        return check(self, pictures)

    monkeypatch.setattr(BackgroundCheck, "check", counted)
    assert assets(workbench, "busy:no")["total"] == len(images)
    assert assets(workbench, "busy:no")["total"] == len(images)

    assert sorted(measured) == sorted(i["id"] for i in images)


def test_used_reads_the_catalog_the_board_and_the_frame_sets(workbench):
    images = render(workbench, count=4)
    a, b, c, d = (i["id"] for i in images[:4])
    state(workbench, [a, b, c], "kept")
    status, made = post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "library_ids": [a]}
    )
    assert status == 200, made
    status, picture = post_json(workbench.base, "/board/picture", {"library_id": b})
    assert status == 200, picture
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{"id": "p", "kind": "picture", "source": picture["source"], "w": 9, "h": 9}]},
    )
    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": [d], "name": "deer"}
    )
    assert status == 200, built

    assert ids_of(assets(workbench, "used:catalog")) == [a]
    assert ids_of(assets(workbench, "used:board")) == [b]
    assert ids_of(assets(workbench, "used:frameset")) == [d]
    assert ids_of(assets(workbench, "used:none state:kept")) == [c]


def test_uses_counts_where_the_assets_to_remove_are_still_used(workbench):
    images = render(workbench, count=4)
    a, b, c, d = (i["id"] for i in images[:4])
    state(workbench, [a, b, c], "kept")
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "library_ids": [a]}
    )
    picture = post_json(workbench.base, "/board/picture", {"library_id": b})[1]
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{"id": "p", "kind": "picture", "source": picture["source"], "w": 9, "h": 9}]},
    )
    post_json(workbench.base, "/build/frames/build", {"render_ids": [d], "name": "deer"})

    none = {"catalog": 0, "board": 0, "frameset": 0, "other_games": 0}
    status, one = post_json(workbench.base, "/assets/uses", {"ids": [a]})
    assert status == 200 and one == {**none, "catalog": 1}
    status, every = post_json(workbench.base, "/assets/uses", {"ids": [a, b, c, d]})
    assert every == {**none, "catalog": 1, "board": 1, "frameset": 1}
    status, nothing = post_json(workbench.base, "/assets/uses", {"ids": [c]})
    assert nothing == none

    status, refused = post_json(workbench.base, "/assets/uses", {"ids": ["nope"]})
    assert status == 404 and refused["code"] == "library.missing"

    # A sheet is no render's: its row has no render to look up, and is still answered for.
    status, packed = post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 1})
    assert status == 200, packed
    (sheet,) = [
        e["id"]
        for e in get_json(workbench.base, "/library.json")["entries"]
        if e["kind"] == "sheet"
    ]
    status, of_sheet = post_json(workbench.base, "/assets/uses", {"ids": [sheet]})
    assert status == 200 and of_sheet["catalog"] == 0
    # Asking removed nothing: the three kept pictures, and the sheet.
    assert len(ids_of(assets(workbench, "state:kept"))) == 4


def test_job_finds_what_one_render_job_made_and_its_retries_join_the_run(workbench):
    earlier = {i["id"] for i in render(workbench, count=2)}
    status, ran = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, ran
    (job,) = ran["last_run"]["jobs"]
    made = set(ran["last_run"]["image_ids"])

    assert set(ids_of(assets(workbench, f"state:review job:{job}"))) == made
    assert not made & earlier
    # Several jobs are any of them; an unknown one made nothing.
    status, more = post_json(workbench.base, "/generate/more", {"image_id": sorted(made)[0]})
    assert status == 200, more
    jobs = more["last_run"]["jobs"]
    assert jobs[0] == job and len(jobs) == 2  # "more like this" folds into the run
    both = set(ids_of(assets(workbench, "job:" + ",".join(jobs))))
    assert both == set(more["last_run"]["image_ids"]) and both > made
    assert assets(workbench, "job:rq-nothing")["total"] == 0
    assert counts(workbench, f"job:{job}")["states"]["to_review"] == len(made)


def test_a_jobs_renders_are_read_back_from_the_line_after_a_restart(workbench):
    render(workbench, count=1)  # the prompts to render
    status, ran = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, ran
    (job,) = ran["last_run"]["jobs"]

    reopened = RenderQueue(workbench.project)  # what a restarted server reads

    assert reopened.images_of([job.upper()]) == set(ran["last_run"]["image_ids"])
    assert reopened.images_of(["rq-nothing"]) == set()


def test_from_finds_what_was_made_from_an_asset(workbench):
    images = render(workbench, count=1)
    status, more = post_json(workbench.base, "/generate/more", {"image_id": images[0]["id"]})
    assert status == 200, more
    newer = {i["id"] for i in more["images"]} - {images[0]["id"]}

    found = set(ids_of(assets(workbench, f"from:{images[0]['id']}")))

    assert found and found <= newer


def test_like_finds_the_assets_of_one_look_group(workbench):
    images = render(workbench, count=4)
    ids = [i["id"] for i in images]
    project_file(workbench.project, "looks").write(
        {
            "groups": [
                {"summary": "a", "ids": ids[:2], "tag": "look-a"},
                {"summary": "b", "ids": ids[2:]},
            ]
        }
    )

    assert sorted(ids_of(assets(workbench, f"like:{ids[0]}"))) == sorted(ids[:2])


def test_character_finds_a_characters_pictures(workbench):
    images = render(workbench, count=2)
    a = images[0]["id"]
    state(workbench, [a], "kept")
    status, _ = post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "library_ids": [a]}
    )
    assert status == 200

    assert ids_of(assets(workbench, "character:mira")) == [a]
    assert assets(workbench, "character:nobody")["total"] == 0
    assert counts(workbench, of="characters") == {"characters": {"Mira": 1}}
    assert counts(workbench, "state:review", of="characters") == {"characters": {}}
    assert counts(workbench, "character:nobody", of="characters") == {"characters": {"Mira": 1}}


def test_a_run_says_its_prompt_and_is_found_by_it_and_by_its_day(workbench):
    images = render(workbench, count=2)

    def runs(find=""):
        path = "/assets/facets?" + urllib.parse.urlencode({"of": "runs", "find": find})
        return get_json(workbench.base, path)["groups"]["runs"]["items"]

    (run,) = runs()
    assert run["count"] == len(images) and run["prompt"]
    today = date.today()
    for find in (run["prompt"][:6], str(today), f"{today.day}. {today.month}.", f"{today:%b}"):
        assert [r["value"] for r in runs(find.upper())] == [run["value"]], find
    assert runs("no run says this") == []


def test_the_search_is_the_librarys_too(workbench):
    images = render(workbench, count=2)
    state(workbench, [images[0]["id"]], "kept")

    found = get_json(workbench.base, "/library.json?q=" + urllib.parse.quote("seed:0..99999999"))

    assert [e["id"] for e in found["entries"]] == [images[0]["id"]]


# ---- the answer -----------------------------------------------------------------------------


def test_a_page_ends_with_where_the_next_starts(workbench):
    images = render(workbench, count=3)

    first = assets(workbench, limit=len(images) - 1)
    rest = assets(workbench, limit=5, after=first["next"])

    assert first["total"] == rest["total"] == len(images) and rest["next"] is None
    assert sorted(ids_of(first) + ids_of(rest)) == sorted(i["id"] for i in images)
    status, refused = asked_for(workbench, "after=nonsense")
    assert status == 400 and refused["code"] == "search.bad_cursor"


def asked_for(workbench, asked):
    """The status and the answer of a search that may be refused."""
    try:
        with urllib.request.urlopen(f"{workbench.base}/assets.json?{asked}") as got:
            return got.status, json.load(got)
    except urllib.error.HTTPError as refused:
        return refused.code, json.load(refused)


def test_a_card_is_what_a_list_draws_and_a_full_row_the_rest(workbench):
    (image, *_) = render(workbench, count=1)

    (card,) = assets(workbench, f"id:{image['id']}", rows="card")["entries"]
    (row,) = assets(workbench, f"id:{image['id']}")["entries"]

    assert card["id"] == image["id"] and card["media"] == "image" and card["exists"] is True
    assert card["state"] == "to_review" and card["seed"] == row["seed"]
    assert "params" not in card and row["params"]
    assert row["prompt"].startswith(card["prompt"].rstrip("…"))


def test_a_search_not_read_whole_says_so_and_strict_refuses_it(workbench):
    render(workbench, count=1)

    said = assets(workbench, "state:keptt tagg:fox")
    status, refused = asked_for(workbench, "strict=yes&q=state%3Akeptt%20tagg%3Afox")

    codes = ["search.bad_value_near", "search.unknown_key_near"]
    assert said["total"] == 0 and [p["code"] for p in said["problems"]] == codes
    assert status == 400 and refused["code"] == codes[0]
    assert refused["params"]["value"] == "keptt"
    assert [e["code"] for e in refused["errors"]] == codes


def test_the_search_describes_its_own_terms(workbench):
    keys = {k["key"]: k for k in get_json(workbench.base, "/assets/search-keys")["keys"]}

    assert keys["state"]["values"] == ["review", "kept", "dropped", "all"]
    assert keys["seed"]["examples"] == ["42", "40..60"] and "values" not in keys["seed"]
    assert keys["tag"]["repeats"] == "all" and keys["kind"]["repeats"] == "any"


def test_only_the_groups_asked_for_are_counted_and_an_unknown_one_is_refused(workbench):
    render(workbench, count=1)

    assert list(counts(workbench, of="tabs,states")) == ["tabs", "states"]
    with pytest.raises(urllib.error.HTTPError) as refused:
        counts(workbench, of="colours")
    assert json.load(refused.value)["code"] == "search.no_group"
