import pytest

from asset_workbench.marks import MAX_TAGS, apply_marks, clean_tags


def test_tags_are_trimmed_lowercased_and_deduplicated_in_order():
    assert clean_tags(["  Frost ", "frost", "Good  Pose", ""]) == ["frost", "good pose"]


def test_a_tag_over_the_length_limit_is_refused_not_cut():
    with pytest.raises(ValueError, match="at most 24"):
        clean_tags(["x" * 25])


def test_more_tags_than_the_limit_are_refused():
    with pytest.raises(ValueError, match="at most"):
        clean_tags([f"t{i}" for i in range(MAX_TAGS + 1)])


def test_an_item_saved_before_marks_existed_reads_as_unmarked():
    assert apply_marks({"id": "a"}) == {"starred": False, "tags": []}


def test_adding_and_removing_tags_keeps_the_rest_and_the_star():
    item = {"starred": True, "tags": ["frost", "pose"]}

    new = apply_marks(item, add_tags=["Antlers"], remove_tags=["POSE"])

    assert new == {"starred": True, "tags": ["frost", "antlers"]}


def test_setting_tags_replaces_them_and_leaves_the_star_alone():
    item = {"starred": True, "tags": ["frost"]}

    assert apply_marks(item, tags=["redo"]) == {"starred": True, "tags": ["redo"]}
