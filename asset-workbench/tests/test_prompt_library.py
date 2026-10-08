import threading

import pytest

from asset_workbench.services.prompt_library import MAX_PROMPT_LENGTH, PromptLibrary


@pytest.fixture
def library(tmp_path):
    return PromptLibrary(tmp_path / "prompt_library.json")


def test_a_saved_prompt_is_listed_with_its_label_and_project(library):
    result = library.add([{"prompt": "a deer, pixel art", "label": "Variation 1"}], project="forest")

    assert result["already"] == 0 and len(result["added"]) == 1
    [entry] = library.entries()
    assert entry["prompt"] == "a deer, pixel art"
    assert entry["label"] == "Variation 1" and entry["project"] == "forest"


def test_the_library_is_still_there_for_a_new_instance_reading_the_same_file(library, tmp_path):
    library.add([{"prompt": "a deer"}], project="forest")

    assert [e["prompt"] for e in PromptLibrary(tmp_path / "prompt_library.json").entries()] == ["a deer"]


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
    assert library.add([{"prompt": "   "}, {}], project="forest") == {"added": [], "already": 0}

    with pytest.raises(ValueError, match="at most"):
        library.add([{"prompt": "x" * (MAX_PROMPT_LENGTH + 1)}], project="forest")
    assert library.entries() == []


def test_a_removed_prompt_is_gone_and_removing_an_unknown_id_changes_nothing(library):
    [entry] = library.add([{"prompt": "a deer"}, ], project="forest")["added"]

    library.remove("nope")
    assert len(library.entries()) == 1
    library.remove(entry["id"])
    assert library.entries() == []


def test_an_entry_hand_edited_without_an_id_is_skipped_not_fatal(library, tmp_path):
    (tmp_path / "prompt_library.json").write_text('[{"prompt": "no id"}, "junk", {"id": "a", "prompt": "ok"}]')

    assert [e["prompt"] for e in library.entries()] == ["ok"]


def test_prompts_saved_at_the_same_time_from_two_threads_all_land(library):
    def save(n):
        library.add([{"prompt": f"prompt {n}"}], project="forest")

    threads = [threading.Thread(target=save, args=(n,)) for n in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert len(library.entries()) == 12
