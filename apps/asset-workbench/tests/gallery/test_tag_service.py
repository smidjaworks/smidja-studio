"""``TagService``, the one way into tags: every kind of owner is tagged through it, and a *by look*
group's tags are rows of the game's (revision 0030), so renaming or removing a tag in the tags tab
reaches a look with no ``looks.json`` written, and an older ``looks.json`` gives its tags to the
catalog once."""

from __future__ import annotations

import json

from conftest import png, refused
from sqlalchemy import text

from asset_workbench.catalog.repository import (
    CatalogRepository,
    LibraryRepository,
    PromptRepository,
)
from asset_workbench.features.gallery import looks
from asset_workbench.marks import MAX_TAGS
from asset_workbench.services import tag_service
from asset_workbench.services.tag_service import LookWords, Owner, TagService


def _rows(session, query: str) -> list[tuple]:
    return [tuple(r) for r in session.connection().execute(text(query)).all()]


def test_every_kind_of_owner_is_tagged_through_the_service(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        session = tags.session  # the test reads the rows the service wrote
        LibraryRepository(session).add([{"id": "e1", "file": "/e1.png", "kind": "still"}])
        (prompt,) = PromptRepository(session).add([{"prompt": "a fox"}], project="g")["ids"]
        catalog = CatalogRepository(session)
        character = catalog.save_character({"name": "Fox", "role": "player"})["id"]
        area = catalog.save_area({"name": "Woods"})["id"]
        background = catalog.save_background({"area_id": area, "name": "Sky", "type": "skybox"})
        asset = catalog.save_asset({"name": "Lantern"})["id"]
        owners = [
            Owner("library", "e1"),
            Owner("prompt", prompt),
            Owner("character", character),
            Owner("background", background["id"]),
            Owner("asset", asset),
        ]

        written = tags.tag(owners, set=["Snow", "fox"])
        tags.tag(owners, add=["dusk"], remove=["snow"])

        assert all(w.tags == ["snow", "fox"] for w in written.values())
        assert tags.tags_of(owners) == {owner: ["fox", "dusk"] for owner in owners}
        assert LibraryRepository(session).entry("e1")["tags"] == ["fox", "dusk"]


def test_a_full_owner_refuses_a_typed_tag_and_changes_nothing(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        LibraryRepository(tags.session).add([{"id": "e1", "file": "/e1.png", "kind": "still"}])
        owner = Owner("library", "e1")
        tags.tag([owner], set=[f"t{n}" for n in range(MAX_TAGS)])

        refused("tag.too_many", tags.tag, [owner], add=["one more"])
        # Taken off first, so there is room.
        assert tags.tag([owner], add=["one more"], remove=["t0"])[owner].added == ["one more"]


def _two_rows(tags: TagService) -> tuple[Owner, Owner]:
    LibraryRepository(tags.session).add(
        [{"id": i, "file": f"/{i}.png", "kind": "still"} for i in ("src", "made")]
    )
    return Owner("library", "src"), Owner("library", "made")


def _sources(session, entry: str) -> list[tuple]:
    return _rows(
        session,
        "SELECT t.name, l.source FROM library_tags l JOIN tags t ON t.id = l.tag_id "
        f"WHERE l.entry_id = '{entry}' ORDER BY l.ordinal",
    )


def test_a_picture_made_from_another_carries_its_typed_and_rule_tags_then_its_own_words(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        source, made = _two_rows(tags)
        tags.tag([source], set=["snow fox noble", "winter"])
        tags.tag([source], add=["frost"], source="rule")
        tags.tag([source], add=["edited", "look-a"], source="app")

        written = tags.inherit(made, source, ["rotate", "Left", "foxgirl"])

        # The source's app words (an edit's, a look's) stay behind; what was typed or put by a
        # rule keeps where it came from, and the edit's words are the app's, cleaned.
        assert written.tags == ["snow fox noble", "winter", "frost", "rotate", "left", "foxgirl"]
        assert written.cut == []
        assert _sources(tags.session, "made") == [
            ("snow fox noble", "hand"),
            ("winter", "hand"),
            ("frost", "rule"),
            ("rotate", "app"),
            ("left", "app"),
            ("foxgirl", "app"),
        ]


def test_an_edit_word_is_read_through_the_games_old_spellings(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        source, made = _two_rows(tags)
        tags.tag([source], set=["fox-girl"])
        tags.rename(tmp_path, "fox-girl", "fox girl")

        assert tags.inherit(made, source, ["Fox-Girl", "moves"]).tags == ["fox girl", "moves"]


def test_a_full_source_keeps_its_typed_tags_and_the_edit_words_that_do_not_fit_are_reported(
    tmp_path,
):
    with tag_service.writing(tmp_path) as tags:
        source, made = _two_rows(tags)
        typed = [f"t{n}" for n in range(12)]
        tags.tag([source], set=typed)

        written = tags.inherit(made, source, ["edited", "variant"])

        assert written.tags == typed
        assert written.cut == ["edited", "variant"]


def test_a_word_too_long_to_be_a_tag_is_left_off_not_cut_short(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        source, made = _two_rows(tags)
        long_name = "princess aurelia of the northern snows"

        written = tags.inherit(made, source, ["rotate", long_name])

        assert written.tags == ["rotate"]
        assert written.cut == [long_name]


def test_a_picture_made_from_nothing_known_carries_only_its_own_words(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        _, made = _two_rows(tags)

        assert tags.inherit(made, None, ["edited"]).tags == ["edited"]
        assert tags.inherit(made, Owner("library", "gone"), ["edited"]).tags == ["edited"]


def _looks_file(folder) -> dict:
    return json.loads((folder / ".asset-workbench" / "looks.json").read_text(encoding="utf-8"))


def _grouped(folder):
    """One look of two renders, its own tag, two kept and one struck, and the renders' rows
    carrying the look's tags (as the looks' routes put them on)."""
    group = {
        "summary": "red dress",
        "ids": ["r1", "r2"],
        "tag": "look-a",
        "name": "Fox",
        "tags": ["red hair", "blue robe"],
        "struck": ["wine glass"],
    }
    saved = looks.save(folder, "describe.json", [group])
    with tag_service.writing(folder) as tags:
        LibraryRepository(tags.session).add(
            [{"id": "e1", "file": "/e1.png", "kind": "still", "tags": ["look-a", "red hair"]}]
        )
    return saved


def test_a_looks_tags_are_rows_and_the_file_keeps_only_who_is_in_it(tmp_path):
    saved = _grouped(tmp_path)

    (group,) = _looks_file(tmp_path)["groups"]
    assert set(group) == {"id", "summary", "ids", "name"}
    (read,) = looks.read(tmp_path, {"r1", "r2"})["groups"]
    assert (read["tag"], read["tags"], read["struck"]) == (
        "look-a",
        ["red hair", "blue robe"],
        ["wine glass"],
    )
    assert read == saved["groups"][0]
    assert "id" not in looks.public(saved)["groups"][0]


def test_a_renamed_tag_reaches_the_look_with_no_file_written(tmp_path):
    _grouped(tmp_path)
    before = (tmp_path / ".asset-workbench" / "looks.json").read_bytes()

    with tag_service.writing(tmp_path) as tags:
        ids = dict(_rows(tags.session, "SELECT name, id FROM tags"))
        tags.rename(tmp_path, "red hair", "auburn hair")
        tags.rename(tmp_path, "look-a", "fox look")
        after = dict(_rows(tags.session, "SELECT name, id FROM tags"))

    assert after["auburn hair"] == ids["red hair"]  # one row renamed
    assert (tmp_path / ".asset-workbench" / "looks.json").read_bytes() == before
    (read,) = looks.read(tmp_path, {"r1", "r2"})["groups"]
    assert (read["tag"], read["tags"]) == ("fox look", ["auburn hair", "blue robe"])


def test_a_removed_tag_leaves_the_look_by_the_cascade(tmp_path):
    _grouped(tmp_path)
    before = (tmp_path / ".asset-workbench" / "looks.json").read_bytes()

    with tag_service.writing(tmp_path) as tags:
        tags.remove(tmp_path, "red hair")
        tags.remove(tmp_path, "look-a")

    assert (tmp_path / ".asset-workbench" / "looks.json").read_bytes() == before
    (read,) = looks.read(tmp_path, {"r1", "r2"})["groups"]
    assert (read["tag"], read["tags"], read["struck"]) == (None, ["blue robe"], ["wine glass"])


def test_a_look_keeps_its_own_tag_when_another_is_merged_into_it(tmp_path):
    _grouped(tmp_path)

    with tag_service.writing(tmp_path) as tags:
        tags.merge(tmp_path, ["red hair"], "look-a")

    (read,) = looks.read(tmp_path, {"r1", "r2"})["groups"]
    assert (read["tag"], read["tags"]) == ("look-a", ["blue robe"])


def test_a_group_gone_takes_its_tags_with_it(tmp_path):
    _grouped(tmp_path)

    looks.save(tmp_path, "describe.json", [{"summary": "blue", "ids": ["r3"], "tag": "look-b"}])

    with tag_service.reading(tmp_path) as tags:
        assert tags is not None
        names = {n for (n,) in _rows(tags.session, "SELECT name FROM tags")}
        links = _rows(tags.session, "SELECT role FROM look_tags")
    assert links == [("look",)]
    # The struck tag only the old group named is gone; what the asset carries stays.
    assert "wine glass" not in names and {"look-a", "red hair", "look-b"} <= names


def test_an_older_looks_file_gives_its_tags_to_the_catalog_once(tmp_path):
    state = tmp_path / ".asset-workbench"
    state.mkdir()
    old = {
        "workflow": "describe.json",
        "made": "2026-10-12T10:00:00+00:00",
        "groups": [
            {
                "summary": "red dress",
                "ids": ["r1"],
                "tag": "look-a",
                "name": None,
                "tags": ["Red Hair"],
                "struck": ["wine glass"],
            },
            {"summary": "blue", "ids": ["r2"]},
        ],
    }
    (state / "looks.json").write_text(json.dumps(old), encoding="utf-8")

    first = looks.read(tmp_path, {"r1", "r2"})

    groups = _looks_file(tmp_path)["groups"]
    assert all("id" in g and not {"tag", "tags", "struck"} & set(g) for g in groups)
    a, b = first["groups"]
    assert (a["tag"], a["tags"], a["struck"]) == ("look-a", ["red hair"], ["wine glass"])
    assert (b["tag"], b["tags"], b["struck"]) == (None, [], [])
    # Once: read again, the same, and the file is not written again.
    written = (state / "looks.json").read_bytes()
    assert looks.read(tmp_path, {"r1", "r2"}) == first
    assert (state / "looks.json").read_bytes() == written
    with tag_service.reading(tmp_path) as tags:
        assert tags is not None
        assert tags.looks([a["id"]]) == {
            a["id"]: LookWords(tag="look-a", tags=["red hair"], struck=["wine glass"])
        }


def test_the_service_names_its_owners_and_reads_back_none_for_an_untagged_one(tmp_path):
    with tag_service.writing(tmp_path) as tags:
        assert tags.tags_of([Owner("library", "nobody")]) == {}
        LibraryRepository(tags.session).add([{"id": "e1", "file": "/e1.png", "kind": "still"}])
        tags.tag([Owner("library", "e1")], set=["fox"])
        # Keyed by the owner it was asked of, untagged ones left out.
        assert tags.tags_of([Owner("library", "nobody"), Owner("library", "e1")]) == {
            Owner("library", "e1"): ["fox"]
        }


def test_a_rename_to_the_same_name_and_a_merge_of_nothing_are_refused(tmp_path):
    _grouped(tmp_path)

    with tag_service.writing(tmp_path) as tags:
        refused("tags.same_name", tags.rename, tmp_path, "red hair", "red hair")
        refused("tags.merge_nothing", tags.merge, tmp_path, ["look-a"], "look-a")
        assert {"red hair", "look-a"} <= {t["tag"] for t in tags.vocabulary(tmp_path)["tags"]}


def _render(folder, render_id):
    file = folder / f"{render_id}.png"
    file.write_bytes(png())
    return {"id": render_id, "file": str(file), "prompt": "a fox"}


def test_held_renders_get_a_row_each_and_their_old_tags_once(tmp_path):
    images = [_render(tmp_path, "r1"), _render(tmp_path, "r2")]
    with tag_service.writing(tmp_path) as tags:
        rows = tags.renders(images, folder=tmp_path, label="g", seed={"r1": ["fox"]})
        assert set(rows) == {"r1", "r2"} and {o.kind for o in rows.values()} == {"library"}
        assert rows["r1"] != rows["r2"]

        assert tags.row_of("r1", tmp_path) == rows["r1"]
        assert tags.row_of("never", tmp_path) is None
        assert tags.render_tags(["r1", "r2", "never"], tmp_path) == {"r1": ["fox"]}

        # Asked again: the same rows; a row with tags keeps them, one with none takes its seed.
        again = tags.renders(
            images, folder=tmp_path, label="g", seed={"r1": ["deer"], "r2": ["dusk"]}
        )
        assert again == rows
        assert tags.render_tags(["r1", "r2"], tmp_path) == {"r1": ["fox"], "r2": ["dusk"]}


def test_a_forgotten_look_takes_its_tags_with_it(tmp_path):
    _grouped(tmp_path)
    (group,) = _looks_file(tmp_path)["groups"]

    with tag_service.writing(tmp_path) as tags:
        assert tags.looks([group["id"]])[group["id"]].tag == "look-a"
        tags.forget_looks([group["id"]])
        assert tags.looks([group["id"]]) == {}
