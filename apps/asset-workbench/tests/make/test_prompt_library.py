import json
import threading
import time

import pytest

from asset_workbench.catalog.repository import PromptRepository
from asset_workbench.services.catalog_database import CatalogDatabase
from conftest import PerCall
from asset_workbench.services.prompt_library import MARKER, MAX_PROMPT_LENGTH, PromptLibrary


def open_library(home):
    catalog = CatalogDatabase(home / "catalog.sqlite3")
    library = PerCall(catalog, lambda s: PromptLibrary(None if s is None else PromptRepository(s), home))
    return library, catalog


def import_old(library, home):
    """What the server does at start: ask first, so that nothing to import makes no catalog."""
    return library.import_json() if PromptLibrary.has_import(home) else None


@pytest.fixture
def library(tmp_path):
    lib, catalog = open_library(tmp_path)
    yield lib
    catalog.close()


def test_a_saved_prompt_is_listed_with_its_label_and_project(library):
    result = library.add([{"prompt": "a deer, pixel art", "label": "Variation 1"}], project="forest")

    assert result["already"] == 0 and len(result["added"]) == 1
    [entry] = library.entries()
    assert entry["prompt"] == "a deer, pixel art"
    assert entry["label"] == "Variation 1" and entry["project"] == "forest"


def test_the_library_is_still_there_for_a_new_instance_reading_the_same_file(library, tmp_path):
    library.add([{"prompt": "a deer"}], project="forest")

    again, catalog = open_library(tmp_path)
    try:
        assert [e["prompt"] for e in again.entries()] == ["a deer"]
    finally:
        catalog.close()


def test_an_empty_library_leaves_no_catalog_file_behind(tmp_path):
    lib, catalog = open_library(tmp_path)

    assert lib.entries() == [] and lib.styles() == [] and lib.searches() == []
    assert lib.facets() == {"tags": [], "projects": []}
    assert not (tmp_path / "catalog.sqlite3").exists()
    catalog.close()


def test_saving_a_prompt_twice_keeps_one_ignoring_case_and_spacing(library):
    library.add([{"prompt": "A deer,  pixel art"}], project="forest")

    again = library.add([{"prompt": "a deer, pixel   art"}, {"prompt": "a fox"}], project="other")

    assert [e["prompt"] for e in again["added"]] == ["a fox"] and again["already"] == 1
    assert len(library.entries()) == 2


def test_the_same_prompt_twice_in_one_save_is_saved_once(library):
    result = library.add([{"prompt": "a deer"}, {"prompt": "A DEER"}], project="forest")

    assert len(result["added"]) == 1 and result["already"] == 1


def test_the_newest_prompt_comes_first(library):
    library.add([{"prompt": "first"}], project="forest")
    library.add([{"prompt": "second"}], project="forest")

    assert [e["prompt"] for e in library.entries()] == ["second", "first"]


def test_blank_prompts_are_ignored_and_a_huge_one_is_refused(library):
    assert library.add([{"prompt": "   "}, {}], project="forest") == {"added": [], "already": 0, "ids": [None, None]}

    with pytest.raises(ValueError, match="at most"):
        library.add([{"prompt": "x" * (MAX_PROMPT_LENGTH + 1)}], project="forest")
    assert library.entries() == []


def test_a_removed_prompt_is_gone_and_removing_an_unknown_id_changes_nothing(library):
    [entry] = library.add([{"prompt": "a deer"}, ], project="forest")["added"]

    library.remove("nope")
    assert len(library.entries()) == 1
    library.remove(entry["id"])
    assert library.entries() == []


def test_prompts_saved_at_the_same_time_from_two_threads_all_land(library):
    def save(n):
        library.add([{"prompt": f"prompt {n}"}], project="forest")

    threads = [threading.Thread(target=save, args=(n,)) for n in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert len(library.entries()) == 12


def test_a_saved_prompt_keeps_its_tags_cleaned_like_an_images(library):
    library.add([{"prompt": "a deer", "tags": ["Enemy", " enemy ", "Forest Folk"]}], project="forest")

    assert library.entries()[0]["tags"] == ["enemy", "forest folk"]


def test_saving_a_prompt_again_adds_the_new_tags_without_a_second_copy(library):
    library.add([{"prompt": "a deer", "tags": ["enemy"]}], project="forest")

    again = library.add([{"prompt": "A DEER", "tags": ["prop", "enemy"]}], project="other")

    assert again["already"] == 1 and again["added"] == []
    [entry] = library.entries()
    assert entry["tags"] == ["enemy", "prop"] and entry["project"] == "forest"


def test_tags_can_be_added_to_and_removed_from_a_saved_prompt(library):
    [entry] = library.add([{"prompt": "a deer", "tags": ["enemy"]}], project="forest")["added"]

    library.tag(entry["id"], add=["Prop"], remove=["enemy"])

    assert library.entries()[0]["tags"] == ["prop"]


def test_a_bad_tag_or_unknown_id_changes_nothing(library):
    [entry] = library.add([{"prompt": "a deer", "tags": ["enemy"]}], project="forest")["added"]

    with pytest.raises(ValueError, match="at most"):
        library.tag(entry["id"], add=["x" * 40])
    with pytest.raises(KeyError):
        library.tag("nope", add=["prop"])
    with pytest.raises(ValueError, match="at most"):
        library.add([{"prompt": "a fox", "tags": ["x" * 40]}], project="forest")
    assert library.entries()[0]["tags"] == ["enemy"] and len(library.entries()) == 1


def test_a_saved_style_is_listed_newest_first_and_survives_a_new_instance(library, tmp_path):
    library.save_style("Pixel, front", "pixel art, front view", project="forest")
    library.save_style("Pixel, side", "pixel art, side view", project="forest")

    again, catalog = open_library(tmp_path)
    try:
        assert [s["name"] for s in again.styles()] == ["Pixel, side", "Pixel, front"]
    finally:
        catalog.close()


def test_saving_a_style_under_a_name_already_used_replaces_its_line(library):
    library.save_style("Pixel, front", "pixel art", project="forest")

    result = library.save_style("  pixel,   FRONT ", "pixel art, front view", project="other")

    assert result["replaced"] is True
    [style] = library.styles()
    assert style["line"] == "pixel art, front view" and style["name"] == "pixel, FRONT"


def test_a_style_needs_a_name_and_some_text_and_is_not_unbounded(library):
    with pytest.raises(ValueError, match="name"):
        library.save_style("  ", "pixel art", project="forest")
    with pytest.raises(ValueError, match="rules are empty"):
        library.save_style("Pixel", "   ", project="forest")
    with pytest.raises(ValueError, match="at most"):
        library.save_style("n" * 61, "pixel art", project="forest")
    assert library.styles() == []


def test_a_removed_style_is_gone_and_styles_do_not_mix_with_prompts(library):
    library.add([{"prompt": "a deer"}], project="forest")
    style = library.save_style("Pixel", "pixel art", project="forest")["style"]

    library.remove_style(style["id"])

    assert library.styles() == [] and [e["prompt"] for e in library.entries()] == ["a deer"]


# ---- the JSON files of earlier versions ------------------------------------------------


def test_the_old_json_library_and_styles_are_imported_once_and_left_in_place(library, tmp_path):
    (tmp_path / "prompt_library.json").write_text(json.dumps([
        {"prompt": "no id"}, "junk",
        {"id": "a1", "prompt": "old one", "label": "L", "project": "forest", "created": "2026-01-01T00:00:00+00:00"},
        {"id": "b2", "prompt": "A  deer", "tags": ["Enemy"]},
        {"id": "c3", "prompt": "a deer"},
    ]))
    (tmp_path / "prompt_styles.json").write_text(json.dumps([
        {"id": "s1", "name": "Pixel", "line": "pixel art", "project": "forest"}, {"name": "no id", "line": "x"},
    ]))

    assert import_old(library, tmp_path) == {"prompts": 2, "styles": 1}

    # the file's order is oldest first, so the last entry is the newest
    assert [e["prompt"] for e in library.entries()] == ["A deer", "old one"]
    old = library.entries()[1]
    assert (old["id"], old["label"], old["project"], old["created"]) == ("a1", "L", "forest", "2026-01-01T00:00:00+00:00")
    assert library.entries()[0]["tags"] == ["enemy"] and library.entries()[0]["id"] == "b2"
    assert [s["name"] for s in library.styles()] == ["Pixel"]
    assert (tmp_path / MARKER).is_file()
    assert (tmp_path / "prompt_library.json").is_file() and (tmp_path / "prompt_styles.json").is_file()

    assert import_old(library, tmp_path) is None  # the marker: not twice
    assert len(library.entries()) == 2


def test_a_prompt_saved_before_tags_existed_imports_as_untagged(library, tmp_path):
    (tmp_path / "prompt_library.json").write_text('[{"id": "a", "prompt": "old one"}]')

    import_old(library, tmp_path)

    assert library.entries()[0]["tags"] == []


def test_nothing_to_import_writes_no_marker_and_no_catalog(library, tmp_path):
    assert import_old(library, tmp_path) is None

    assert not (tmp_path / MARKER).exists() and not (tmp_path / "catalog.sqlite3").exists()


# ---- search -----------------------------------------------------------------------------


@pytest.fixture
def stocked(library):
    library.add([
        {"prompt": "pixel art fox girl, side view, idle pose", "label": "Idle", "tags": ["idle", "fox"]},
        {"prompt": "fox girl walk cycle, 8 frames", "tags": ["walk", "fox"]},
        {"prompt": "chibi fox girl, big eyes", "tags": ["idle"]},
    ], project="fox-girl")
    library.add([{"prompt": "oak tree, 100% pixel_art tile", "tags": ["tile"]}], project="Forest Tiles")
    return library


def found(library, query, **kw):
    return [e["prompt"] for e in library.search(query, **kw)["entries"]]


def test_words_must_all_appear_in_the_prompt_label_project_or_tags(stocked):
    assert len(found(stocked, "")) == 4
    assert found(stocked, "FOX walk") == ["fox girl walk cycle, 8 frames"]
    assert found(stocked, "idle") == ["chibi fox girl, big eyes", "pixel art fox girl, side view, idle pose"]
    assert found(stocked, "forest") == ["oak tree, 100% pixel_art tile"]  # its project
    assert found(stocked, '"fox girl, big"') == ["chibi fox girl, big eyes"]
    assert found(stocked, "nothing like this") == []


def test_key_value_terms_narrow_by_tag_project_and_label(stocked):
    assert len(found(stocked, "tag:fox")) == 2
    assert found(stocked, "tag:fox tag:walk") == ["fox girl walk cycle, 8 frames"]
    assert found(stocked, "tag:fox -tag:idle") == ["fox girl walk cycle, 8 frames"]
    assert len(found(stocked, "project:FOX-GIRL")) == 3
    assert found(stocked, 'project:"forest tiles"') == ["oak tree, 100% pixel_art tile"]
    assert len(found(stocked, "-project:fox-girl")) == 1
    assert len(found(stocked, 'project:fox-girl project:"forest tiles"')) == 4  # a project is one OR the other
    assert found(stocked, "label:idle") == ["pixel art fox girl, side view, idle pose"]
    assert found(stocked, "tag:fox -tag:walk -tag:idle") == []


def test_an_unknown_key_or_a_stray_dash_is_just_a_word(stocked):
    stocked.add([{"prompt": "see http://example.com for -ish colours"}], project="x")

    assert found(stocked, "http://example.com") == ["see http://example.com for -ish colours"]
    assert found(stocked, "-ish") == ["see http://example.com for -ish colours"]


def test_percent_and_underscore_in_a_search_are_not_wildcards(stocked):
    assert found(stocked, "100%") == ["oak tree, 100% pixel_art tile"]
    assert found(stocked, "pixel_art") == ["oak tree, 100% pixel_art tile"]
    assert found(stocked, "pixel_") == ["oak tree, 100% pixel_art tile"]
    assert found(stocked, "%") == ["oak tree, 100% pixel_art tile"]
    assert found(stocked, "_") == ["oak tree, 100% pixel_art tile"]


def test_a_page_of_results_says_how_many_there_are_in_all(stocked):
    first = stocked.search("fox", limit=2)
    rest = stocked.search("fox", limit=2, offset=2)

    assert first["total"] == 3 and len(first["entries"]) == 2 and len(rest["entries"]) == 1
    assert {e["id"] for e in first["entries"]}.isdisjoint(e["id"] for e in rest["entries"])


def test_facets_count_tags_and_projects_most_used_first(stocked):
    assert stocked.facets() == {
        "tags": [["fox", 2], ["idle", 2], ["tile", 1], ["walk", 1]],
        "projects": [["fox-girl", 3], ["Forest Tiles", 1]],
    }


def test_removing_a_prompt_takes_its_tags_with_it(stocked):
    [entry] = stocked.search("walk")["entries"]

    stocked.remove(entry["id"])

    assert ["walk", 1] not in stocked.facets()["tags"] and len(stocked.entries()) == 3


def test_a_search_of_thousands_of_prompts_is_quick(library):
    library.add(
        [{"prompt": f"fox girl number {n}, pose {n % 7}", "tags": [f"t{n % 20}"]} for n in range(5000)],
        project="big",
    )

    started = time.perf_counter()
    result = library.search("fox tag:t3 pose 4", limit=50)
    took = time.perf_counter() - started

    assert result["total"] > 0 and took < 0.5


# ---- saved searches -----------------------------------------------------------------------


def test_a_search_can_be_kept_under_a_name_and_naming_it_again_replaces_it(library):
    first = library.save_search("Idle foxes", "tag:idle fox")
    library.save_search("Walks", "tag:walk")
    again = library.save_search("  idle   FOXES ", "tag:idle project:fox-girl")

    assert first["replaced"] is False and again["replaced"] is True
    assert [(s["name"], s["query"]) for s in library.searches()] == [
        ("idle FOXES", "tag:idle project:fox-girl"), ("Walks", "tag:walk"),
    ]  # in the order first saved
    assert again["search"]["id"] == first["search"]["id"]


def test_a_search_needs_a_name_and_a_query_and_is_not_unbounded(library):
    with pytest.raises(ValueError, match="name"):
        library.save_search(" ", "tag:idle")
    with pytest.raises(ValueError, match="empty"):
        library.save_search("Idle", "  ")
    with pytest.raises(ValueError, match="at most"):
        library.save_search("n" * 61, "tag:idle")
    with pytest.raises(ValueError, match="at most"):
        library.save_search("Idle", "x" * 501)
    assert library.searches() == []


def test_a_removed_search_is_gone(library):
    saved = library.save_search("Idle", "tag:idle")["search"]

    library.remove_search("nope")
    library.remove_search(saved["id"])

    assert library.searches() == []


# ---- variations ---------------------------------------------------------------------------


@pytest.fixture
def family(library):
    """A deer with two variations, one of which has a variation of its own, and a loner."""
    [deer] = library.add([{"prompt": "a deer"}], project="forest")["added"]
    young = library.add([{"prompt": "a young deer", "parent_id": deer["id"]}], project="forest")["added"][0]
    library.add([{"prompt": "a deer at night", "parent_id": deer["id"]}], project="forest")
    library.add([{"prompt": "a fawn in the snow", "parent_id": young["id"]}], project="forest")
    library.add([{"prompt": "an oak tree"}], project="forest")
    return library, deer, young


def test_a_prompt_saved_with_a_parent_is_filed_under_it_and_the_parent_counts_its_variations(family):
    library, deer, young = family

    by_text = {e["prompt"]: e for e in library.entries()}

    assert by_text["a deer"]["parent_id"] is None and by_text["a deer"]["variations"] == 2
    assert by_text["a young deer"]["parent_id"] == deer["id"] and by_text["a young deer"]["variations"] == 1
    assert by_text["an oak tree"]["variations"] == 0


def test_the_roots_and_one_prompts_variations_can_be_listed_apart(family):
    library, deer, _ = family

    assert [e["prompt"] for e in library.search("", roots=True)["entries"]] == ["an oak tree", "a deer"]
    kids = library.search("", parent=deer["id"])
    assert kids["total"] == 2 and {e["prompt"] for e in kids["entries"]} == {"a young deer", "a deer at night"}
    assert [e["prompt"] for e in library.search("night", parent=deer["id"])["entries"]] == ["a deer at night"]


def test_the_flag_terms_find_roots_variations_and_prompts_with_variations(family):
    library, _, _ = family

    assert {e["prompt"] for e in library.search("is:root")["entries"]} == {"a deer", "an oak tree"}
    assert len(library.search("is:variation")["entries"]) == 3
    assert {e["prompt"] for e in library.search("has:variations")["entries"]} == {"a deer", "a young deer"}
    assert [e["prompt"] for e in library.search("has:variations is:variation")["entries"]] == ["a young deer"]


def test_ids_say_which_saved_prompt_each_item_is_new_or_already_there(library):
    first = library.add([{"prompt": "a deer"}], project="forest")

    again = library.add([{"prompt": "  "}, {"prompt": "A DEER"}, {"prompt": "a fox"}], project="forest")

    assert again["ids"][0] is None and again["ids"][1] == first["added"][0]["id"]
    assert again["ids"][2] == again["added"][0]["id"]


def test_a_prompt_already_saved_takes_a_parent_only_if_it_had_none(family):
    library, deer, young = family
    [loner] = [e for e in library.entries() if e["prompt"] == "an oak tree"]

    library.add([{"prompt": "an oak tree", "parent_id": deer["id"]}], project="forest")
    assert [e for e in library.entries() if e["id"] == loner["id"]][0]["parent_id"] == deer["id"]

    library.add([{"prompt": "an oak tree", "parent_id": young["id"]}], project="forest")
    assert [e for e in library.entries() if e["id"] == loner["id"]][0]["parent_id"] == deer["id"]


def test_a_parent_that_does_not_exist_or_would_make_a_loop_is_saved_without_it(family):
    library, deer, young = family

    ghost = library.add([{"prompt": "a ghost deer", "parent_id": "nope0000"}], project="forest")["added"][0]
    library.add([{"prompt": "a deer", "parent_id": young["id"]}], project="forest")  # deer is young's parent

    assert ghost["parent_id"] is None
    assert [e for e in library.entries() if e["id"] == deer["id"]][0]["parent_id"] is None


def test_a_prompt_can_be_moved_under_another_or_made_a_root_again(family):
    library, deer, young = family
    [loner] = [e for e in library.entries() if e["prompt"] == "an oak tree"]

    assert library.set_parent(loner["id"], deer["id"])["parent_id"] == deer["id"]
    assert library.search("", parent=deer["id"])["total"] == 3
    assert library.set_parent(loner["id"], None)["parent_id"] is None
    assert library.search("", parent=deer["id"])["total"] == 2


def test_a_prompt_cannot_be_moved_under_itself_or_its_own_variation(family):
    library, deer, young = family

    with pytest.raises(ValueError, match="itself"):
        library.set_parent(deer["id"], deer["id"])
    with pytest.raises(ValueError, match="itself"):
        library.set_parent(deer["id"], young["id"])
    with pytest.raises(KeyError):
        library.set_parent("nope0000", deer["id"])
    with pytest.raises(KeyError):
        library.set_parent(deer["id"], "nope0000")
    assert [e for e in library.entries() if e["id"] == deer["id"]][0]["parent_id"] is None


def test_removing_a_prompt_leaves_its_variations_as_roots(family):
    library, deer, young = family

    library.remove(deer["id"])

    entries = {e["prompt"]: e for e in library.entries()}
    assert "a deer" not in entries
    assert entries["a young deer"]["parent_id"] is None and entries["a deer at night"]["parent_id"] is None
    assert entries["a fawn in the snow"]["parent_id"] == young["id"]


@pytest.fixture
def edited(library):
    """A deer edited twice, so it has two earlier texts."""
    [deer] = library.add([{"prompt": "a deer", "label": "deer"}], project="forest")["added"]
    library.edit(deer["id"], "a stag")
    library.edit(deer["id"], "a stag at dawn")
    return library, deer


def test_editing_a_saved_prompt_changes_its_text_and_keeps_the_old_one_as_a_version(edited):
    library, deer = edited

    [now] = library.entries()
    versions = library.versions(deer["id"])

    assert now["prompt"] == "a stag at dawn" and now["versions"] == 2 and now["label"] == "deer"
    assert [v["prompt"] for v in versions] == ["a stag at dawn", "a stag", "a deer"]
    assert versions[0]["current"] and not versions[1]["current"] and versions[1]["note"] == "edited"


def test_an_edit_that_changes_nothing_keeps_no_version_and_a_new_label_alone_keeps_none(library):
    [deer] = library.add([{"prompt": "a deer"}], project="forest")["added"]

    library.edit(deer["id"], "a   deer ")
    relabelled = library.edit(deer["id"], "a deer", "the deer")

    assert relabelled["label"] == "the deer" and relabelled["versions"] == 0
    assert len(library.versions(deer["id"])) == 1


def test_an_edit_that_is_empty_too_long_or_another_saved_prompt_is_refused(library):
    [deer] = library.add([{"prompt": "a deer"}], project="forest")["added"]
    library.add([{"prompt": "a fox"}], project="forest")

    for bad in ("  ", "x" * (MAX_PROMPT_LENGTH + 1), "A  FOX"):
        with pytest.raises(ValueError):
            library.edit(deer["id"], bad)
    with pytest.raises(KeyError):
        library.edit("nope0000", "a boar")
    assert library.entries()[-1]["prompt"] == "a deer"


def test_an_edited_prompt_is_still_found_by_its_new_text_and_a_new_save_of_the_old_text_is_new(edited):
    library, deer = edited

    assert [e["id"] for e in library.search("dawn")["entries"]] == [deer["id"]]
    assert library.search('"a deer"')["total"] == 0  # the old text is gone (the label "deer" is not it)
    assert library.add([{"prompt": "a deer"}], project="forest")["already"] == 0


def test_restoring_a_version_makes_its_text_current_and_keeps_the_text_it_replaced(edited):
    library, deer = edited
    older = library.versions(deer["id"])[2]

    restored = library.restore(deer["id"], older["id"])

    assert restored["prompt"] == "a deer" and restored["versions"] == 3
    versions = library.versions(deer["id"])
    assert [v["prompt"] for v in versions] == ["a deer", "a stag at dawn", "a stag", "a deer"]
    assert versions[1]["note"] == "restored"


def test_a_version_of_another_prompt_or_an_unknown_one_cannot_be_restored(edited):
    library, deer = edited
    [other] = library.add([{"prompt": "a fox"}], project="forest")["added"]
    library.edit(other["id"], "a red fox")
    foreign = library.versions(other["id"])[1]["id"]

    for entry, version in ((deer["id"], foreign), (deer["id"], "nope0000"), ("nope0000", foreign)):
        with pytest.raises(KeyError):
            library.restore(entry, version)
    with pytest.raises(KeyError):
        library.versions("nope0000")


def test_removing_an_edited_prompt_removes_its_versions_too(edited):
    library, deer = edited

    library.remove(deer["id"])

    assert library.entries() == []
    [again] = library.add([{"prompt": "a deer"}], project="forest")["added"]
    assert again["versions"] == 0
