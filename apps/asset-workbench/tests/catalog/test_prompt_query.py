from asset_workbench.catalog.prompt_query import Query, parse


def test_an_empty_or_blank_search_means_everything():
    assert parse("").is_empty() and parse("   ").is_empty() and parse(None).is_empty()


def test_words_are_lowercased_and_split_on_spaces():
    assert parse("Fox  GIRL walk").words == ["fox", "girl", "walk"]


def test_quotes_keep_a_phrase_together():
    assert parse('"fox girl" walk').words == ["fox girl", "walk"]
    assert parse('"  fox   girl "').words == ["fox girl"]


def test_key_value_terms_are_read_with_their_negation():
    q = parse('tag:Idle -tag:old project:"Fox Girl" -project:x label:Lantern')

    assert q == Query(
        tags=["idle"],
        not_tags=["old"],
        projects=["fox girl"],
        not_projects=["x"],
        labels=["lantern"],
    )


def test_a_key_is_not_case_sensitive():
    assert parse("TAG:Idle").tags == ["idle"]


def test_an_unknown_key_a_dash_or_a_missing_value_is_a_word():
    assert parse("http://x.test").words == ["http://x.test"]
    assert parse("-ish").words == ["-ish"]
    assert parse("-label:x").words == ["-label:x"]
    assert parse("tag:").words == ["tag:"]
    assert parse("note:fox").words == ["note:fox"]


def test_flag_terms_are_read_and_other_values_are_words():
    assert parse("IS:Root has:variations").flags == ["is:root", "has:variations"]
    assert parse("is:variation walk").words == ["walk"]
    assert not parse("is:variation").is_empty()
    assert parse("is:blue").words == ["is:blue"]
    assert parse("-is:root").words == ["-is:root"]
    assert parse("has:children").words == ["has:children"]


def test_an_unclosed_quote_still_means_something():
    assert parse('tag:idle "fox').words == ["fox"]
