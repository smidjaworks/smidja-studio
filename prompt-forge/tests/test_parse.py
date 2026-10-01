import pytest

from prompt_forge.parse import parse_variations


def test_a_json_object_with_variations_is_parsed():
    text = '{"variations": [{"label": "Fawn", "prompt": "a small fawn", "axes": ["size and age"]}]}'
    variations = parse_variations(text)

    assert len(variations) == 1
    assert variations[0].label == "Fawn"
    assert variations[0].prompt == "a small fawn"
    assert variations[0].axes == ("size and age",)
    assert variations[0].index == 0


def test_a_bare_json_array_is_parsed():
    text = '[{"prompt": "one"}, {"prompt": "two"}]'
    variations = parse_variations(text)

    assert [v.prompt for v in variations] == ["one", "two"]
    assert [v.index for v in variations] == [0, 1]


def test_json_wrapped_in_prose_and_a_fence_is_still_found():
    text = 'Sure! Here you go:\n```json\n{"variations": [{"prompt": "a deer"}]}\n```\nHope that helps.'
    variations = parse_variations(text)

    assert len(variations) == 1
    assert variations[0].prompt == "a deer"


def test_the_fenced_block_fallback_reads_labels_and_blocks():
    text = (
        "Fawn — young, small\n"
        "```\na small spotted fawn\n```\n"
        "Elder stag — old, huge\n"
        "```\na massive elder stag\n```\n"
    )
    variations = parse_variations(text)

    assert [v.label for v in variations] == ["Fawn — young, small", "Elder stag — old, huge"]
    assert variations[1].prompt == "a massive elder stag"


def test_an_empty_reply_is_an_error():
    with pytest.raises(ValueError, match="empty"):
        parse_variations("   ")


def test_a_reply_with_no_prompts_is_an_error():
    with pytest.raises(ValueError, match="could not find"):
        parse_variations("I could not think of any variations, sorry.")
