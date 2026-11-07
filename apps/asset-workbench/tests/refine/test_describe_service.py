import pytest

from asset_workbench.services.describe_service import (
    DescribeService,
    build_instruction,
    builtin_presets,
    labelled_suffix,
    parse_characteristics,
)


def test_labelled_lines_become_items_and_style_words_go_to_the_rules():
    parsed = parse_characteristics(
        "subject: a fox girl\nstyle: pixel art\npalette: orange and teal"
    )

    assert parsed["prose"] is False
    assert [(i["label"], i["target"]) for i in parsed["items"]] == [
        ("subject", "anchor"),
        ("style", "rules"),
        ("palette", "rules"),
    ]
    assert parsed["items"][0]["text"] == "a fox girl"


def test_bullets_bold_labels_and_numbering_are_read_as_labels():
    parsed = parse_characteristics(
        "- **Subject**: a deer\n2. Lighting: soft front light\n* outfit: green scarf"
    )

    assert [(i["label"], i["text"]) for i in parsed["items"]] == [
        ("subject", "a deer"),
        ("lighting", "soft front light"),
        ("outfit", "green scarf"),
    ]


def test_an_unlabelled_line_after_an_item_continues_it():
    parsed = parse_characteristics("features: golden eyes\nand a white tail tip")
    assert parsed["items"] == [
        {"label": "features", "text": "golden eyes and a white tail tip", "target": "anchor"}
    ]


def test_a_code_fence_around_the_answer_is_not_part_of_any_line():
    parsed = parse_characteristics("```text\nsubject: a fox girl\nlighting: flat light\n```")

    assert parsed["prose"] is False
    assert [i["text"] for i in parsed["items"]] == ["a fox girl", "flat light"]


def test_an_answer_with_no_labels_is_one_prose_block():
    parsed = parse_characteristics("A fox girl standing, drawn in pixel art.\nShe wears a scarf.")

    assert parsed["prose"] is True
    assert [i["label"] for i in parsed["items"]] == ["description"]
    assert (
        parsed["items"][0]["text"] == "A fox girl standing, drawn in pixel art. She wears a scarf."
    )


def test_a_long_sentence_with_a_colon_is_not_taken_for_a_label():
    parsed = parse_characteristics("Here is what I can see in this particular picture today: a fox")
    assert parsed["prose"] is True


def test_an_empty_answer_has_no_items_and_is_not_prose():
    assert parse_characteristics("  \n") == {"items": [], "prose": False}


def test_labelled_mode_asks_for_the_format_and_free_mode_sends_the_words_as_written():
    assert build_instruction("list the palette", "labelled").endswith(labelled_suffix())
    assert build_instruction("  list the palette ", "free") == "list the palette"


@pytest.mark.parametrize(
    "text, shape, message",
    [
        ("   ", "free", "write what"),
        ("x" * 5000, "free", "longer than"),
        ("ok", "loud", "shape must be"),
    ],
)
def test_a_bad_question_is_refused_with_the_reason(text, shape, message):
    with pytest.raises(ValueError, match=message):
        build_instruction(text, shape)


def test_the_built_in_presets_come_first_and_are_marked_built_in(tmp_path):
    presets = DescribeService(tmp_path / "describe_presets.json").presets()

    assert [p["id"] for p in presets] == [b["id"] for b in builtin_presets()]
    assert all(p["builtin"] and not p["edited"] for p in presets)


def test_a_preset_of_your_own_is_kept_and_survives_a_restart(tmp_path):
    path = tmp_path / "describe_presets.json"
    saved = DescribeService(path).save_preset("palette for UI", "list hex colours")

    again = DescribeService(path).presets()
    assert again[-1] == {
        "id": saved["id"],
        "name": "palette for UI",
        "text": "list hex colours",
        "builtin": False,
        "edited": False,
    }


def test_editing_a_built_in_keeps_its_id_and_removing_the_edit_resets_it(tmp_path):
    service = DescribeService(tmp_path / "describe_presets.json")
    original = next(p for p in service.presets() if p["id"] == "style")["text"]

    service.save_preset("Style only", "only the line work", "style")
    edited = next(p for p in service.presets() if p["id"] == "style")
    assert (
        edited["text"] == "only the line work"
        and edited["edited"]
        and len(service.presets()) == len(builtin_presets())
    )

    service.remove_preset("style")
    assert next(p for p in service.presets() if p["id"] == "style")["text"] == original


def test_removing_your_own_preset_deletes_it_and_an_unknown_one_is_an_error(tmp_path):
    service = DescribeService(tmp_path / "describe_presets.json")
    saved = service.save_preset("mine", "something")

    service.remove_preset(saved["id"])
    assert all(p["builtin"] for p in service.presets())
    with pytest.raises(KeyError):
        service.remove_preset(saved["id"])
    with pytest.raises(KeyError):
        service.save_preset("x", "y", "nope")


def test_a_preset_needs_a_name_and_a_question(tmp_path):
    service = DescribeService(tmp_path / "describe_presets.json")
    with pytest.raises(ValueError, match="name"):
        service.save_preset("  ", "text")
    with pytest.raises(ValueError, match="write what"):
        service.save_preset("name", " ")


def test_a_hand_edited_preset_file_with_junk_in_it_still_loads(tmp_path):
    path = tmp_path / "describe_presets.json"
    path.write_text('["junk", {"id": "a"}, {"id": "b", "name": "ok", "text": "fine"}]')

    assert [p["id"] for p in DescribeService(path).presets()][-1] == "b"
