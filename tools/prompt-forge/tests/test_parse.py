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
    text = (
        'Sure! Here you go:\n```json\n{"variations": [{"prompt": "a deer"}]}\n```\nHope that helps.'
    )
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


def test_a_block_right_after_another_takes_no_label_from_its_body():
    text = "Fawn\n```\na small fawn\nlast line of fawn\n```\n```\na stag\n```\n"
    variations = parse_variations(text)

    assert [v.label for v in variations] == ["Fawn", "Variation 2"]
    assert variations[1].prompt == "a stag"


def test_an_empty_reply_is_an_error():
    with pytest.raises(ValueError, match="empty"):
        parse_variations("   ")


def test_a_reply_with_no_prompts_is_an_error():
    with pytest.raises(ValueError, match="could not find"):
        parse_variations("I could not think of any variations, sorry.")


def test_a_reply_still_arriving_yields_the_variations_finished_so_far():
    from prompt_forge.parse import parse_partial

    text = (
        '{"variations": [{"label": "Fawn", "prompt": "a small fawn", "axes": ["size"]}, '
        '{"label": "Elder", "prompt": "a massive eld'
    )

    done, writing = parse_partial(text)

    assert [v.label for v in done] == ["Fawn"]
    assert writing == {"label": "Elder", "prompt": "a massive eld"}


def test_a_partial_reply_between_objects_has_nothing_being_written():
    from prompt_forge.parse import parse_partial

    done, writing = parse_partial('{"variations": [{"label": "A", "prompt": "p"}, ')

    assert len(done) == 1
    assert writing is None


def test_braces_and_quotes_inside_a_prompt_do_not_end_the_object_early():
    from prompt_forge.parse import parse_partial

    text = '{"variations": [{"label": "A", "prompt": "a \\"quoted\\" } brace"}, {"label": "B"'

    done, writing = parse_partial(text)

    assert [v.prompt for v in done] == ['a "quoted" } brace']
    assert writing["label"] == "B"


def test_text_that_is_not_json_yields_nothing_until_it_is_complete():
    from prompt_forge.parse import parse_partial

    assert parse_partial("Fawn\n```\na small fawn\n```") == ([], None)
    assert parse_partial("") == ([], None)


def test_a_song_s_caption_is_its_prompt_and_its_lyrics_ride_along():
    reply = '{"variations": [{"label": "Boss — fast", "caption": "A driving boss theme.", "lyrics": "[intro]\\n[outro]", "axes": ["Energy"]}]}'

    (song,) = parse_variations(reply)

    assert (song.prompt, song.lyrics, song.axes) == (
        "A driving boss theme.",
        "[intro]\n[outro]",
        ("Energy",),
    )


def test_the_music_skill_s_caption_and_lyrics_blocks_pair_up_into_songs():
    reply = (
        "Variant A — acoustic take\nCaption\n```text\nA calm harp theme.\n```\nLyrics\n```text\n[intro]\n[outro]\n```\n"
        "Variant B — choir\nCaption\n```text\nA choir hymn.\n```\nLyrics\n```text\n[verse]\nlight on the hill\n```\n"
    )

    songs = parse_variations(reply)

    assert [(s.label, s.prompt, s.lyrics) for s in songs] == [
        ("Variant A — acoustic take", "A calm harp theme.", "[intro]\n[outro]"),
        ("Variant B — choir", "A choir hymn.", "[verse]\nlight on the hill"),
    ]


def test_a_song_still_arriving_shows_its_caption_and_lyrics_so_far():
    from prompt_forge.parse import parse_partial

    done, writing = parse_partial(
        '{"variations": [{"label": "A", "caption": "A harp theme", "lyrics": "[intro]\\nla'
    )

    assert done == [] and writing == {
        "label": "A",
        "prompt": "A harp theme",
        "lyrics": "[intro]\nla",
    }


TWO = '{"variations": [{"label": "A", "prompt": "a fawn"}, {"label": "B", "prompt": "a stag"}]}'


@pytest.mark.parametrize(
    "text, prompts",
    [
        pytest.param(f"Here are the [2] variations:\n{TWO}", ["a fawn", "a stag"], id="a bracket"),
        pytest.param(
            f'<think>Maybe {{"label": "x"}} or {{"variations": [{{"prompt": "no"}}]}}</think>\n{TWO}',
            ["a fawn", "a stag"],
            id="thoughts",
        ),
        pytest.param(TWO.replace("}]}", "},]}"), ["a fawn", "a stag"], id="a trailing comma"),
        pytest.param(TWO[: TWO.index("stag")], ["a fawn"], id="cut at the token limit"),
        pytest.param(
            TWO.replace("a stag", "a stag\nat dawn"), ["a fawn", "a stag\nat dawn"], id="a newline"
        ),
        pytest.param(
            TWO.replace('"a fawn"', '{"text": "a fawn"}'),
            ["a stag"],
            id="a prompt that is an object",
        ),
    ],
)
def test_the_whole_reply_reads_as_it_did_while_it_arrived(text, prompts):
    from prompt_forge.parse import parse_partial

    assert [v.prompt for v in parse_variations(text)] == prompts
    assert [v.prompt for v in parse_partial(text)[0]] == prompts


def test_a_reply_that_never_left_its_thoughts_has_no_prompts():
    with pytest.raises(ValueError, match="could not find"):
        parse_variations(f"<think>Perhaps {TWO}")


def test_only_a_list_left_open_was_cut():
    from prompt_forge.parse import was_cut

    assert was_cut(TWO[: TWO.index("stag")])
    assert was_cut(TWO[: TWO.index(', {"label": "B"')])
    assert not was_cut(TWO)
    assert not was_cut(TWO.replace("}]}", "},]}"))
    assert not was_cut("Fawn\n```\na small fawn\n```")
