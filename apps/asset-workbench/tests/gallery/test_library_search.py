"""The library's search, sorts, pages and counts, as the server answers them."""

import urllib.parse
from pathlib import Path

import pytest
from conftest import get_json, post_json, render

from asset_workbench.catalog import library_query
from asset_workbench.catalog.repository import LibraryRepository
from asset_workbench.services.catalog_database import CatalogDatabase, for_project
from asset_workbench.services.gallery_service import GalleryService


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


def ids(service, text="", **kw):
    return [e["id"] for e in service.search(text, **kw)["entries"]]


def test_parsing_reads_the_terms_and_leaves_unknown_ones_as_words():
    q = library_query.parse(
        'tag:Fox -tag:old project:"fox girl" -project:x label:mira kind:sheet kind:bogus '
        'starred:yes missing:no http://x "red fox"'
    )

    assert (q.tags, q.not_tags, q.projects, q.not_projects, q.labels) == (
        ["fox"],
        ["old"],
        ["fox girl"],
        ["x"],
        ["mira"],
    )
    assert q.kinds == ["sheet"] and q.starred is True and q.missing is False
    assert q.words == ["kind:bogus", "http://x", "red fox"]
    assert library_query.parse("").is_empty() and not q.is_empty()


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
        ("starred:yes", ["fox1", "gone"]),
        ("starred:no", ["old", "fox1", "fox2", "sheet", "gone"]),
        ("missing:yes", ["gone"]),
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


def test_pages_and_the_total(library):
    first = library.search("", sort="newest", limit=2)
    rest = library.search("", sort="newest", limit=2, offset=2)
    missing = library.search("missing:yes", limit=1, offset=1)

    assert [e["id"] for e in first["entries"]] == ["gone", "fox2"] and first["total"] == 5
    assert [e["id"] for e in rest["entries"]] == ["sheet", "fox1"] and rest["total"] == 5
    assert missing == {"entries": [], "total": 1}


def test_an_answer_carries_its_marks_kind_and_whether_the_file_is_there(library):
    by_id = {e["id"]: e for e in library.search("")["entries"]}

    assert by_id["fox1"]["tags"] == ["fox", "idle"] and by_id["fox1"]["starred"] is True
    assert by_id["old"]["kind"] == "still" and by_id["old"]["exists"] is True
    assert by_id["gone"]["exists"] is False


def test_facets_count_the_library_and_what_the_search_leaves(library):
    whole = library.facets("")
    foxes = library.facets('project:"fox girl"')

    assert whole["total"] == 5 and whole["missing"] == 1
    assert whole["kinds"] == {"still": 3, "sheet": 1, "clip": 1}
    assert whole["projects"] == [["Birds", 1], ["Fox Girl", 3]]
    assert whole["tags"] == [["fox", 2], ["idle", 1], ["run", 1], ["walk", 1]]
    assert whole["matched"] == {"count": 5, "starred": 2, "tags": whole["tags"]}
    assert foxes["total"] == 5 and foxes["kinds"] == whole["kinds"]  # the whole library's stay
    assert foxes["matched"] == {
        "count": 3,
        "starred": 1,
        "tags": [["fox", 2], ["idle", 1], ["run", 1], ["walk", 1]],
    }
    assert library.facets("missing:yes")["matched"] == {"count": 1, "starred": 1, "tags": []}
    assert library.facets("tag:fox fox")["matched"] == {
        "count": 2,
        "starred": 1,
        "tags": [["fox", 2], ["idle", 1], ["run", 1]],
    }


def test_count_follows_marks(library):
    assert library.count("tag:fox") == 2
    library.mark(["sheet"], add_tags=["fox"])
    assert library.count("tag:fox") == 3
    assert library.count("missing:yes starred:yes") == 1


def test_an_empty_library_answers_without_making_a_file(db):
    service = GalleryService(db)

    assert service.search("fox", limit=5) == {"entries": [], "total": 0}
    assert service.facets("tag:x")["total"] == 0 and service.count("x") == 0
    assert not db.exists()


def test_the_routes_page_count_and_count_collections(workbench):
    images = render(workbench, count=3)
    post_json(workbench.base, "/assets/state", {"ids": [i["id"] for i in images], "state": "kept"})
    entries = get_json(workbench.base, "/library.json")["entries"]
    first = entries[0]["id"]
    post_json(workbench.base, "/library/mark", {"ids": [first], "add_tags": ["frost"]})
    post_json(workbench.base, "/library-collections/save", {"name": "Frost", "query": "tag:frost"})

    page = get_json(
        workbench.base,
        "/library.json?" + urllib.parse.urlencode({"sort": "oldest", "limit": 1, "offset": 1}),
    )
    found = get_json(workbench.base, "/library.json?q=tag%3Afrost")
    facets = get_json(workbench.base, "/library/facets?q=tag%3Afrost")
    collections = get_json(workbench.base, "/library-collections.json")["collections"]

    assert page["total"] == len(entries) and [e["id"] for e in page["entries"]] == [
        entries[1]["id"]
    ]
    assert [e["id"] for e in found["entries"]] == [first] and found["total"] == 1
    assert facets["total"] == len(entries) and facets["matched"]["count"] == 1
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
