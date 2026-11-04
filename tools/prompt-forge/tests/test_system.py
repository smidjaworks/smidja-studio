import pytest

from prompt_forge.system import build_messages, system_prompt


def test_the_qwen_system_prompt_carries_the_axes_and_the_json_contract():
    prompt = system_prompt("qwen", count=8)

    assert "Variation axes" in prompt
    assert "Size and age" in prompt
    assert "Sentences, not tags" in prompt  # a Qwen formatting rule
    assert '"variations"' in prompt
    assert "exactly 8 items" in prompt


def test_the_h3_system_prompt_swaps_in_the_h3_contract():
    prompt = system_prompt("h3", count=4)

    assert "integrated_multimodal_description" in prompt
    assert "exactly 4 items" in prompt
    assert "Sentences, not tags" not in prompt  # the Qwen rule is gone


def test_an_unknown_target_model_is_refused():
    with pytest.raises(ValueError, match="target_model"):
        system_prompt("dalle")


def test_build_messages_puts_the_anchor_and_count_in_the_user_turn():
    messages = build_messages(anchor="a deer with antlers", count=6)

    assert [m["role"] for m in messages] == ["system", "user"]
    assert "a deer with antlers" in messages[1]["content"]
    assert "6 variation prompts" in messages[1]["content"]


def test_build_messages_carries_a_rough_idea_and_axis_hints():
    messages = build_messages(
        idea="some kind of forest guardian", axes=("element", "spirit and myth")
    )

    user = messages[1]["content"]
    assert "forest guardian" in user
    assert "element, spirit and myth" in user


def test_build_messages_puts_the_rules_in_the_user_turn_and_says_not_to_negate():
    messages = build_messages(anchor="a deer", rules="no wings, under 40 words")

    user = messages[1]["content"]
    assert "no wings, under 40 words" in user
    assert "never write it as a negation" in user


def test_build_messages_leaves_the_rules_section_out_when_the_rules_are_blank():
    for blank in (None, "", "   "):
        user = build_messages(anchor="a deer", rules=blank)[1]["content"]
        assert "Rules from the user" not in user


def test_build_messages_needs_an_anchor_or_an_idea():
    with pytest.raises(ValueError, match="anchor"):
        build_messages()


def test_build_messages_lists_the_existing_prompts_and_asks_for_different_ones():
    user = build_messages(anchor="a deer", existing=("a small fawn", "an elder stag"))[1]["content"]

    assert "- a small fawn" in user and "- an elder stag" in user
    assert "Do not repeat" in user


def test_build_messages_leaves_the_existing_section_out_when_there_are_none():
    assert "already written" not in build_messages(anchor="a deer")[1]["content"]


def test_the_music_system_prompt_brings_its_own_method_and_asks_for_caption_and_lyrics():
    text = system_prompt("music", count=4)

    assert "MiniMax Music 3" in text and "Axes for music" in text
    assert "Variation axes" not in text  # the sprite axes stay out of a song batch
    assert '"caption"' in text and '"lyrics"' in text and "exactly 4 items" in text


def test_parts_replace_the_embedded_pieces_they_name_and_leave_the_rest():
    own = system_prompt("qwen", count=3)
    given = system_prompt("qwen", count=3, parts={"method": "MY METHOD", "qwen": "MY QWEN"})

    assert "MY METHOD" in given and "MY QWEN" in given
    assert "Sentences, not tags" not in given  # the Qwen rules came from the caller
    assert "Variation axes" in given  # the axes were not given, so prompt-forge's own
    assert system_prompt("qwen", count=3, parts={}) == own


def test_parts_reach_the_system_message_and_a_song_reads_its_own_part():
    messages = build_messages(anchor="a calm song", target_model="music", parts={"music": "SONG"})

    assert "SONG" in messages[0]["content"] and "Axes for music" not in messages[0]["content"]


def test_a_part_that_is_not_one_is_refused():
    with pytest.raises(ValueError, match="parts names one of"):
        system_prompt("qwen", parts={"methods": "typo"})
