"""The library's search, sorts, pages and counts, as the server answers them."""

import urllib.parse
from pathlib import Path

import pytest
from conftest import get_json, post_json, render
from sqlalchemy import text

from asset_workbench.catalog import library_query
from asset_workbench.catalog.library_query import Term
from asset_workbench.catalog.repository import LibraryRepository
from asset_workbench.catalog.repository.library_search import LibrarySearch
from asset_workbench.features.gallery.asset_facts import AssetFacts
from asset_workbench.features.gallery.assets import AssetsService
from asset_workbench.features.gallery.missing_files import MissingFiles
from asset_workbench.features.make.backgrounds import BackgroundCheck
from asset_workbench.services.catalog_database import CatalogDatabase, for_project
from asset_workbench.services.gallery_service import GalleryService
from sprite_workbench.web.errors import Invalid


@pytest.fixture
def db(tmp_path):
    database = CatalogDatabase(tmp_path / "catalog.sqlite3")
    yield database
    database.close()


@pytest.fixture
def library(tmp_path, db):
    """Five entries, oldest first: a still with no kind or date, two fox stills, a sheet and a
    clip whose file is gone."""

    def kept(name):
        path = tmp_path / name
        path.write_bytes(b"\x89PNG")
        return str(path)

    service = GalleryService(db)
    service.append(
        [
            {"id": "old", "file": kept("old.png"), "prompt": "An owl at night", "project": "Birds"},
            {
                "id": "fox1",
                "file": kept("fox1.png"),
                "prompt": "a red fox, http://x",
                "label": "Mira",
                "project": "Fox Girl",
                "created": "2026-10-01T00:00:00",
                "tags": ["fox", "idle"],
                "starred": True,
            },
            {
                "id": "fox2",
                "file": kept("fox2.png"),
                "prompt": "a fox running",
                "project": "Fox Girl",
                "created": "2026-10-03T00:00:00",
                "tags": ["fox", "run"],
            },
            {
                "id": "sheet",
                "file": kept("sheet.png"),
                "kind": "sheet",
                "label": "walk cycle",
                "project": "Fox Girl",
                "created": "2026-10-02T00:00:00",
                "tags": ["walk"],
            },
            {
                "id": "gone",
                "file": str(tmp_path / "gone.mp4"),
                "kind": "clip",
                "prompt": "a wolf howls",
                "created": "2026-10-04T00:00:00",
                "starred": True,
            },
        ]
    )
    return service


def asked(service, text, ask, **kw):
    """What ``ask`` (a method of ``LibrarySearch``) says of ``text``, the kept ones alone unless
    ``states`` says otherwise."""
    q = library_query.parse(text)
    with service._db.reading() as session:
        repo = LibraryRepository(session)
        held = AssetFacts(repo, None, MissingFiles()).held(q, counts_missing=True)
        return getattr(LibrarySearch(repo, held), ask)(q, **kw)


def search(service, text="", **kw):
    return asked(service, text, "page", **{"sort": "kept", **kw})


def ids(service, text="", **kw):
    return [e["id"] for e in search(service, text, **kw)["entries"]]


def test_every_term_follows_the_same_rules():
    q = library_query.parse(
        'tag:Fox -tag:old,worn project:"fox girl",Den label:mira kind:sheet,clip starred:no '
        '-walk "red fox" http://x'
    )

    assert q.terms == [
        Term("tag", ("fox",)),
        Term("tag", ("old", "worn"), negated=True),
        Term("project", ("fox girl", "den")),
        Term("label", ("mira",)),
        Term("kind", ("sheet", "clip")),
        Term("starred", (False,)),
        Term("", ("walk",), negated=True),
        Term("", ("red fox",)),
        Term("", ("http://x",)),
    ]
    assert q.problems == [] and not q.is_unreadable
    assert library_query.parse("").is_empty() and not q.is_empty()


@pytest.mark.parametrize(
    "text, code, params, at",
    [
        ("fox tagg:old", "search.unknown_key_near", {"key": "tagg", "near": "tag"}, 4),
        ("zzz:old", "search.unknown_key", {"key": "zzz"}, 0),
        (
            "state:keptt",
            "search.bad_value_near",
            {
                "key": "state",
                "near": "kept",
                "takes": "review, kept, dropped, all",
                "value": "keptt",
            },
            0,
        ),
        (
            "kind:zzz",
            "search.bad_value",
            {"key": "kind", "takes": ", ".join(library_query.KINDS), "value": "zzz"},
            0,
        ),
        ("seed:", "search.no_value", {"key": "seed", "takes": "42, 40..60"}, 0),
    ],
)
def test_what_cannot_be_read_is_said_with_where_it_stands(text, code, params, at):
    (problem,) = library_query.parse(text).problems

    assert (problem["code"], problem["params"], problem["at"]) == (code, params, at)
    assert problem["term"] == text.split()[-1]


def test_a_value_a_key_cannot_take_finds_nothing_and_an_unknown_key_is_a_word():
    assert library_query.parse("state:keptt").is_unreadable
    # One value of several that reads is searched; the other is said.
    some = library_query.parse("kind:sheet,sheep")
    assert some.terms == [Term("kind", ("sheet",))] and len(some.problems) == 1
    assert not some.is_unreadable
    assert library_query.parse("tagg:fox").terms == [Term("", ("tagg:fox",))]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("", ["old", "fox1", "fox2", "sheet", "gone"]),
        ("fox", ["fox1", "fox2", "sheet"]),  # in a prompt, a tag, or the project
        ("MIRA", ["fox1"]),  # the label, any case
        ("owl night", ["old"]),
        ("http://x", ["fox1"]),  # a colon word is a word
        ("tag:fox tag:run", ["fox2"]),
        ("tag:fox -tag:run", ["fox1"]),
        ('project:"fox girl"', ["fox1", "fox2", "sheet"]),
        ('-project:"fox girl"', ["old", "gone"]),  # an entry with no project is not in it
        ("project:birds project:nope", ["old"]),
        ("label:walk", ["sheet"]),
        ("kind:still", ["old", "fox1", "fox2"]),  # no kind reads as a still
        ("kind:sheet kind:clip", ["sheet", "gone"]),
        ("kind:sheet,clip", ["sheet", "gone"]),
        ("kind:sheet kind:bogus", []),  # never more than was asked
        ("tag:run,walk", ["fox2", "sheet"]),
        ("-tag:run,walk", ["old", "fox1", "gone"]),
        ("fox -running", ["fox1", "sheet"]),
        ("-fox", ["old", "gone"]),
        ("media:video", ["gone"]),
        ("media:image -kind:sheet", ["old", "fox1", "fox2"]),
        ("id:fox1,gone,nope", ["fox1", "gone"]),
        ("ow", ["old", "gone"]),  # too short for the word index: owl, howls
        ("red fox, http", ["fox1"]),
        ("starred:yes", ["fox1", "gone"]),
        ("starred:no", ["old", "fox2", "sheet"]),
        ("missing:yes", ["gone"]),
        ("missing:no", ["old", "fox1", "fox2", "sheet"]),
        ("missing:yes kind:still", []),
        ("nothing-like-this", []),
    ],
)
def test_a_search_keeps_what_fits(library, text, expected):
    assert ids(library, text) == expected


def test_a_word_of_the_games_own_name_finds_what_is_about_it_not_all_that_was_made_in_it(tmp_path):
    root = tmp_path / "fox game"
    root.mkdir()
    service = GalleryService(for_project(root))

    def entry(name, prompt, project, made_in=None):
        said = {"id": name, "file": str(root / f"{name}.png"), "prompt": prompt}
        return {**said, "project": project, **({"project_path": str(made_in)} if made_in else {})}

    service.append(
        [
            entry("fox", "a red fox", "Fox Game", root),
            entry("owl", "an owl", "Fox Game", root),
            entry("stone", "a stone", "Fox Game"),  # one whose game was never written down
            entry("copied", "a lantern", "Fox Den", tmp_path / "den"),
        ]
    )

    assert ids(service, "fox") == ["fox", "copied"]
    assert ids(service, "game") == []
    assert ids(service, 'project:"fox game"') == ["fox", "owl", "stone"]  # asked for by name


def test_missing_asks_the_disk_among_the_states_the_search_asks(library, tmp_path):
    # A render never kept whose file is gone: found by a search of every state, as the
    # board's list_pictures asks, not only by the library's kept-only default.
    library.append([{"id": "lost", "file": str(tmp_path / "lost.png"), "state": "to_review"}])

    assert ids(library, "missing:yes") == ["gone"]
    assert sorted(ids(library, "missing:yes", states=None)) == ["gone", "lost"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Šedý", ["wolf"]),
        ("šedý vlk", ["wolf"]),
        ("ŘÍŠE", ["wolf"]),  # the project, as a word
        ("label:Šedý", ["wolf"]),
        ("project:Říše", ["wolf"]),
        ("project:říše", ["wolf"]),
        ("-project:říše", ["old", "fox1", "fox2", "sheet", "gone"]),
        ("tab:Úkol", ["wolf"]),
        ("pipeline:Žár", ["wolf"]),
    ],
)
def test_a_search_finds_capitals_outside_ascii(library, tmp_path, text, expected):
    file = tmp_path / "wolf.png"
    file.write_bytes(b"\x89PNG")
    entry = {"id": "wolf", "file": str(file), "label": "Šedý vlk", "project": "Říše"}
    library.append([{**entry, "tab": "Úkol", "params": {"workflow": "Žár.json"}}])

    assert ids(library, text) == expected


def test_the_sorts(library):
    assert ids(library, sort="newest") == [
        "gone",
        "fox2",
        "sheet",
        "fox1",
        "old",
    ]  # no date goes last
    assert ids(library, sort="oldest") == ["old", "fox1", "sheet", "fox2", "gone"]
    assert ids(library, sort="starred") == ["gone", "fox1", "fox2", "sheet", "old"]


@pytest.mark.parametrize("sort", ["newest", "oldest", "starred", "kept", "best"])
def test_the_pages_put_together_are_the_whole_list(library, sort):
    whole = ids(library, "", sort=sort)
    met, after = [], None
    for _ in range(9):
        page = search(library, sort=sort, limit=2, after=after)
        met += [e["id"] for e in page["entries"]]
        after = page["next"]
        assert page["total"] == 5
        if after is None:
            break

    assert met == whole and len(whole) == 5


def test_what_lands_between_two_pages_shifts_nothing(library, tmp_path):
    first = search(library, sort="newest", limit=2)
    new = {"id": "new", "file": str(tmp_path / "n.png"), "created": "2026-10-09T00:00:00"}
    library.append([new])
    library.remove("gone")

    rest = search(library, sort="newest", limit=2, after=first["next"])

    assert [e["id"] for e in rest["entries"]] == ["sheet", "fox1"]


@pytest.mark.parametrize("cursor", ["nonsense", "WzFd", "bnVsbA", "W10"])
def test_a_cursor_not_of_this_search_is_refused(library, cursor):
    with pytest.raises(Invalid) as refused:
        search(library, sort="newest", after=cursor)
    assert refused.value.code == "search.bad_cursor"

    other = search(library, sort="oldest", limit=1)["next"]
    with pytest.raises(Invalid):
        search(library, sort="newest", after=other)


def test_best_puts_a_name_before_a_tag_and_a_tag_before_the_prompt(library, tmp_path):
    def entry(name, **said):
        return {"id": name, "file": str(tmp_path / f"{name}.png"), **said}

    library.append(
        [
            entry("told", prompt="a lantern stands on the long stone wall by the sea at night"),
            entry("tagged", prompt="a stone wall", tags=["lantern"]),
            entry("named", prompt="a stone wall", label="lantern"),
        ]
    )

    assert ids(library, "lantern", sort="best") == ["named", "tagged", "told"]
    assert ids(library, "tag:fox", sort="best") == ["fox2", "fox1"]  # no words: newest first


def test_an_answer_carries_its_marks_kind_and_whether_the_file_is_there(library):
    service = AssetsService(library, library._db, None, BackgroundCheck(), Path)  # pyright: ignore[reportArgumentType] -- nothing is saved here
    by_id = {e["id"]: e for e in service.search("state:kept")["entries"]}

    assert by_id["fox1"]["tags"] == ["fox", "idle"] and by_id["fox1"]["starred"] is True
    assert by_id["old"]["kind"] == "still" and by_id["old"]["exists"] is True
    assert by_id["gone"]["exists"] is False


def counted(service, text="", groups=("kinds", "projects", "tags", "marks"), **kw):
    """The counts as ``{group: {value: count}}``, those of none left out."""
    counts = asked(service, text, "counts", groups=groups, **kw)
    found = {
        name: {one["value"]: one["count"] for one in group["items"] if one["count"]}
        for name, group in counts["groups"].items()
    }
    return {"count": counts["count"], **found}


def test_the_counts_say_what_another_choice_would_find(library):
    assert counted(library) == {
        "count": 5,
        "kinds": {"still": 3, "clip": 1, "sheet": 1},
        "projects": {"Fox Girl": 3, "Birds": 1},
        "tags": {"fox": 2, "idle": 1, "run": 1, "walk": 1},
        "marks": {"starred": 2, "missing": 1},
    }
    # A group leaves its own term out; the others are counted within it.
    sheets = counted(library, "kind:sheet")
    assert sheets["count"] == 1 and sheets["kinds"] == {"still": 3, "clip": 1, "sheet": 1}
    assert sheets["projects"] == {"Fox Girl": 1} and sheets["tags"] == {"walk": 1}
    # Another tag narrows, so the tags are counted within the tag chosen.
    assert counted(library, "tag:fox")["tags"] == {"fox": 2, "idle": 1, "run": 1}


def test_the_counts_are_the_first_few_and_found_by_what_they_hold(library):
    top = asked(library, "", "counts", groups=["tags"], top=1)["groups"]["tags"]
    found = asked(library, "", "counts", groups=["tags"], find="AL")["groups"]["tags"]

    assert top == {"items": [{"value": "fox", "count": 2}], "more": 3}
    assert found == {"items": [{"value": "walk", "count": 1}], "more": 0}


def test_count_follows_marks(library):
    assert asked(library, "tag:fox", "count") == 2
    library.mark(["sheet"], add_tags=["fox"])
    assert asked(library, "tag:fox", "count") == 3
    assert asked(library, "missing:yes starred:yes", "count") == 1


def test_the_word_index_follows_every_write(library, tmp_path):
    file = tmp_path / "fox1.png"
    library.mark(["fox1"], add_tags=["amber glow"])
    assert ids(library, "amber") == ["fox1"]
    library.mark(["fox1"], remove_tags=["amber glow"])
    assert ids(library, "amber") == []

    with library._db.writing() as session:
        session.execute(text("UPDATE tags SET name = 'vixen' WHERE name = 'fox'"))
    assert ids(library, "vixen") == ["fox1", "fox2"]

    with library._db.writing() as session:
        session.execute(text("UPDATE library_entries SET label = 'Ember' WHERE id = 'fox1'"))
    assert ids(library, "ember") == ["fox1"] and ids(library, "mira") == []
    library.remove("fox1")
    assert ids(library, "ember") == []
    library.append([{"id": "back", "file": str(file), "label": "Ember again"}])
    assert ids(library, "ember") == ["back"]


def test_the_routes_page_count_and_count_collections(workbench):
    images = render(workbench, count=3)
    post_json(workbench.base, "/assets/state", {"ids": [i["id"] for i in images], "state": "kept"})
    entries = get_json(workbench.base, "/library.json")["entries"]
    first = entries[0]["id"]
    post_json(workbench.base, "/library/mark", {"ids": [first], "add_tags": ["frost"]})
    post_json(workbench.base, "/library-collections/save", {"name": "Frost", "query": "tag:frost"})

    page = get_json(
        workbench.base,
        "/library.json?" + urllib.parse.urlencode({"sort": "oldest", "limit": 1}),
    )
    following = get_json(
        workbench.base,
        "/library.json?"
        + urllib.parse.urlencode({"sort": "oldest", "limit": 1, "after": page["next"]}),
    )
    found = get_json(workbench.base, "/library.json?q=tag%3Afrost")
    collections = get_json(workbench.base, "/library-collections.json")["collections"]

    assert page["total"] == len(entries)
    assert [e["id"] for e in page["entries"] + following["entries"]] == [
        e["id"] for e in entries[:2]
    ]
    assert [e["id"] for e in found["entries"]] == [first] and found["total"] == 1
    assert [(c["name"], c["count"]) for c in collections] == [("Frost", 1)]


def test_renders_named_are_kept_in_the_library_as_their_assets(workbench):
    images = render(workbench, count=3)
    ids = [i["id"] for i in images]
    get_json(workbench.base, "/assets.json")  # every render is an asset to review now

    status, kept = post_json(workbench.base, "/library/keep", {"render_ids": ids[1::-1]})
    assert status == 200
    entries = get_json(workbench.base, "/library.json")["entries"]
    assert {e["render_id"] for e in entries} == set(ids[:2])
    # The asset a render had becomes its library entry: the id stays.
    assert kept["ids"] == [ids[1], ids[0]]
    by_render = {e["render_id"]: e["id"] for e in entries}
    assert kept["ids"] == [by_render[ids[1]], by_render[ids[0]]]
    # Asked again, nothing is added and the same entries are answered.
    assert post_json(workbench.base, "/library/keep", {"render_ids": ids[:1]})[1]["ids"] == [
        by_render[ids[0]]
    ]
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2
    status, refused = post_json(workbench.base, "/library/keep", {"render_ids": ["nope"]})
    assert status == 404 and refused["code"] == "render.missing"


def test_a_copy_left_in_the_library_folder_is_kept_again_not_refused(workbench):
    image = render(workbench, count=1)[0]
    _, first = post_json(workbench.base, "/library/keep", {"render_ids": [image["id"]]})
    (entry,) = get_json(workbench.base, "/library.json")["entries"]
    # The entry forgotten, its copy left in the library folder.
    with for_project(workbench.project).writing() as session:
        LibraryRepository(session).remove(first["ids"][0])

    status, kept = post_json(workbench.base, "/library/keep", {"render_ids": [image["id"]]})

    assert status == 200, kept
    (again,) = get_json(workbench.base, "/library.json")["entries"]
    assert again["file"] == entry["file"] and kept["ids"] == [again["id"]]
    assert [p.name for p in workbench.library.iterdir()] == [Path(entry["file"]).name]


def test_another_picture_under_a_copys_name_is_left_alone(workbench, tmp_path):
    image = render(workbench, count=1)[0]
    _, first = post_json(workbench.base, "/library/keep", {"render_ids": [image["id"]]})
    (entry,) = get_json(workbench.base, "/library.json")["entries"]
    with for_project(workbench.project).writing() as session:
        LibraryRepository(session).remove(first["ids"][0])
    Path(entry["file"]).write_bytes(b"another picture")

    status, _ = post_json(workbench.base, "/library/keep", {"render_ids": [image["id"]]})

    assert status == 200
    (again,) = get_json(workbench.base, "/library.json")["entries"]
    assert again["file"] != entry["file"] and Path(again["file"]).is_file()
    assert Path(entry["file"]).read_bytes() == b"another picture"
