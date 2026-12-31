"""The game's one vocabulary of tags (the game place's tags tab) and describe's tag suggestions:
counted across the catalog, the assets, the saved prompts and the renders; renamed, merged and
removed in all of them at once; an old spelling saving as the kept tag."""

import json

import pytest
from conftest import Answers, FakeComfyClient, capture_comfy, get_json, post_json, render

from asset_workbench.catalog.tag_words import as_tag, look_alike_groups, look_key, sort_words
from asset_workbench.features.gallery import tag_suggest
from asset_workbench.marks import apply_marks, clean_tags
from asset_workbench.model_prompts import render as model_prompt
from asset_workbench.projectdir import project_file
from asset_workbench.services import tag_service
from asset_workbench.services.tag_service import LookWords

# ---- the words: look-alikes and sorting, no model -------------------------------------------


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("pixel-art", "pixelart"),
        ("pixel art", "pixel_art"),
        ("robe", "robes"),
        ("box", "boxes"),
        ("berry", "berries"),
        ("shoe", "shoes"),
    ],
)
def test_two_spellings_of_one_tag_read_alike(a, b):
    assert look_key(a) == look_key(b)


@pytest.mark.parametrize(("a", "b"), [("glass", "glas"), ("cat", "cart"), ("bus", "bu")])
def test_tags_that_differ_do_not(a, b):
    assert look_key(a) != look_key(b)


def test_a_look_alike_group_keeps_the_most_used_tag_and_offers_the_others():
    totals = {"pixel-art": 40, "pixelart": 3, "pixel art": 1, "castle": 9, "robe": 2, "robes": 2}

    groups = look_alike_groups(totals)

    assert groups == [
        {"tag": "pixel-art", "others": ["pixel art", "pixelart"]},
        {"tag": "robe", "others": ["robes"]},
    ]


def test_a_pair_marked_not_the_same_is_no_longer_offered():
    totals = {"pixel-art": 40, "pixelart": 3, "pixel art": 1}

    assert look_alike_groups(totals, [("pixelart", "pixel-art")]) == [
        {"tag": "pixel-art", "others": ["pixel art"]}
    ]
    assert look_alike_groups(totals, [("pixel-art", "pixelart"), ("pixel art", "pixel-art")]) == []


def test_a_word_said_is_written_as_a_tag():
    assert as_tag("  Red Hair. ") == "red-hair"
    assert as_tag('"wine"') == "wine"
    assert as_tag("") is None and as_tag("x" * 30) is None


def test_words_are_sorted_into_the_game_s_tags_old_spellings_look_alikes_and_new():
    found = sort_words(
        ["front", "foxgirl", "pixel art", "robes", "red hair", "front"],
        ["fox-girl", "front", "pixel-art", "robe"],
        {"foxgirl": "fox-girl"},
    )

    assert found["listed"] == ["front", "fox-girl", "pixel-art", "robe"]
    # "pixel art" is pixel-art as a tag is written; "robes" only looks like robe.
    assert found["said_as"] == [
        {"word": "foxgirl", "tag": "fox-girl"},
        {"word": "robes", "tag": "robe"},
    ]
    assert found["new"] == ["red-hair"]


def test_an_alias_saves_as_the_kept_tag_and_removes_it_too():
    aliases = {"foxgirl": "fox-girl"}

    assert clean_tags(["FoxGirl", "fox-girl", "castle"], aliases=aliases) == ["fox-girl", "castle"]
    assert (
        apply_marks({"tags": ["fox-girl"]}, remove_tags=["foxgirl"], aliases=aliases)["tags"] == []
    )


# ---- the question and the answer -------------------------------------------------------------


def test_the_question_names_the_game_s_tags_and_asks_for_a_list():
    asked = tag_suggest.question(["fox-girl", "castle"], prompts=model_prompt)

    assert "fox-girl, castle" in asked and asked.endswith("separated by commas, and nothing else.")
    assert "already uses" not in tag_suggest.question([], prompts=model_prompt)


def test_an_answer_is_read_into_words_whatever_its_wrapping():
    answer = "```\nTags: fox girl, Kimono; red hair\n- goblet\n2. front view\n```"

    assert tag_suggest.words_of(answer) == [
        "fox girl",
        "kimono",
        "red hair",
        "goblet",
        "front view",
    ]


def test_the_writer_places_the_words_spelling_could_not_and_only_on_the_game_s_tags():
    writer = Answers(json.dumps({"tags": {"kimono": "robe", "goblet": "wine", "hat": "crown?"}}))

    found = tag_suggest.sort_answer(
        "fox girl, kimono, goblet, hat",
        ["fox-girl", "robe", "wine"],
        {},
        writer,
        prompts=model_prompt,
    )

    assert found["listed"] == ["fox-girl", "robe", "wine"]
    assert found["said_as"] == [
        {"word": "kimono", "tag": "robe"},
        {"word": "goblet", "tag": "wine"},
    ]
    assert found["new"] == ["hat"] and found["sorted_by"] == "writer"
    assert "robe, wine" in writer.messages[1]["content"]


# ---- the vocabulary across the stores ----------------------------------------------------------


def _vocabulary(workbench):
    return get_json(workbench.base, "/tags.json")


def _row(vocabulary, tag):
    return next((r for r in vocabulary["tags"] if r["tag"] == tag), None)


def _post(workbench, path, body, status=200):
    got, answer = post_json(workbench.base, path, body)
    assert got == status, answer
    return answer


@pytest.fixture
def stocked(workbench):
    """A character, a kept asset, a saved prompt and renders, sharing some tags."""
    images = render(workbench, count=3)
    ids = [i["id"] for i in images]
    _post(workbench, "/generate/mark", {"ids": ids, "add_tags": ["fox-girl"]})
    _post(workbench, "/generate/mark", {"ids": ids[:1], "add_tags": ["foxgirl", "pixelart"]})
    _post(workbench, "/assets/state", {"ids": ids[1:2], "state": "kept"})
    _post(workbench, "/assets/mark", {"ids": ids[1:2], "add_tags": ["pixel-art", "castle"]})
    character = _post(
        workbench,
        "/catalog/characters/save",
        {"name": "Fox Girl", "role": "player", "tags": ["fox-girl", "castle"]},
    )
    _post(
        workbench,
        "/prompt-library/add",
        {"prompts": [{"prompt": "a fox girl in a castle", "tags": ["foxgirl", "pixel-art"]}]},
    )
    workbench.renders = ids
    workbench.character = character["id"]
    return workbench


def test_every_tag_of_the_game_is_counted_in_each_store(stocked):
    vocabulary = _vocabulary(stocked)

    fox = _row(vocabulary, "fox-girl")
    renders = len(stocked.renders)
    assert (fox["catalog"], fox["prompts"], fox["renders"]) == (1, 0, renders)
    assert fox["assets"] == renders and fox["total"] == 1 + renders  # a render is an asset: once
    assert _row(vocabulary, "foxgirl")["prompts"] == 1
    # Tagged in the assets once kept: a render's tags are its row's, so the renders count it.
    castle = _row(vocabulary, "castle")
    assert (castle["catalog"], castle["assets"], castle["renders"]) == (1, 1, 1)
    assert castle["total"] == 2
    assert vocabulary["tags"][0]["tag"] == "fox-girl"  # most used first
    assert {"tag": "fox-girl", "others": ["foxgirl"]} in vocabulary["look_alike"]
    assert {"tag": "pixel-art", "others": ["pixelart"]} in vocabulary["look_alike"]


def test_a_merge_rewrites_the_tag_everywhere_and_keeps_the_old_spelling(stocked):
    answer = _post(stocked, "/tags/merge", {"tags": ["foxgirl"], "into": "fox-girl"})

    assert answer["done"]["changed"] == {"catalog": 0, "assets": 1, "prompts": 1, "renders": 1}
    assert _row(answer, "foxgirl") is None
    assert _row(answer, "fox-girl")["aliases"] == ["foxgirl"]
    assert _row(answer, "fox-girl")["prompts"] == 1
    images = get_json(stocked.base, "/generate/images.json")["images"]
    assert all("foxgirl" not in i["tags"] for i in images)
    prompts = get_json(stocked.base, "/prompt-library.json")["entries"]
    assert prompts[0]["tags"] == ["fox-girl", "pixel-art"]

    # Typed the old way later, anywhere, it saves as the kept tag.
    marked = _post(stocked, "/generate/mark", {"ids": stocked.renders[2:], "add_tags": ["FOXGIRL"]})
    assert marked["items"][0]["tags"].count("fox-girl") == 1 and "foxgirl" not in str(marked)
    _post(stocked, "/catalog/characters/save", {"id": stocked.character, "tags": ["foxgirl"]})
    assert get_json(stocked.base, "/catalog.json")["characters"][0]["tags"] == ["fox-girl"]


def test_a_rename_moves_the_tag_and_a_name_in_use_is_a_merge(stocked):
    answer = _post(stocked, "/tags/rename", {"tag": "castle", "to": "Keep"})

    assert _row(answer, "keep")["catalog"] == 1 and _row(answer, "keep")["aliases"] == ["castle"]
    assert _row(answer, "castle") is None
    character = get_json(stocked.base, "/catalog.json")["characters"][0]
    assert character["tags"] == ["fox-girl", "keep"]

    refused = _post(stocked, "/tags/rename", {"tag": "keep", "to": "fox-girl"}, status=409)
    assert refused["code"] == "tags.name_taken"
    missing = _post(stocked, "/tags/rename", {"tag": "moat", "to": "ditch"}, status=404)
    assert missing["code"] == "tags.missing"


def test_renaming_back_to_an_old_spelling_forgets_it_as_an_alias(stocked):
    _post(stocked, "/tags/rename", {"tag": "castle", "to": "keep"})
    answer = _post(stocked, "/tags/rename", {"tag": "keep", "to": "castle"})

    assert _row(answer, "castle")["aliases"] == ["keep"]
    assert answer["aliases"] == {"keep": "castle"}


def test_removing_a_tag_takes_it_off_everything_and_its_rules_go(stocked):
    _post(stocked, "/tags/merge", {"tags": ["pixelart"], "into": "pixel-art"})
    _post(
        stocked, "/catalog/tag-rules/save", {"field": "prompt", "value": "fox", "tag": "pixel-art"}
    )

    answer = _post(stocked, "/tags/remove", {"tag": "pixel-art"})

    assert _row(answer, "pixel-art") is None and "pixelart" not in answer["aliases"]
    assert get_json(stocked.base, "/catalog.json")["tag_rules"] == []
    assets = get_json(stocked.base, "/assets.json?rows=full&q=state:all")["entries"]
    assert all("pixel-art" not in e["tags"] for e in assets)


def test_not_the_same_stops_the_pair_being_offered(stocked):
    answer = _post(stocked, "/tags/apart", {"tags": ["fox-girl", "foxgirl"]})

    assert {"tag": "fox-girl", "others": ["foxgirl"]} not in answer["look_alike"]
    assert _post(stocked, "/tags/apart", {"tags": ["castle", "castle"]}, 400)["code"] == (
        "tags.apart_one"
    )


def test_a_tag_made_by_hand_is_listed_before_anything_carries_it(stocked):
    answer = _post(stocked, "/tags/new", {"tag": " Wine "})

    assert _row(answer, "wine") == {
        "tag": "wine",
        "aliases": [],
        "catalog": 0,
        "assets": 0,
        "prompts": 0,
        "renders": 0,
        "made": True,
        "total": 0,
    }
    assert _post(stocked, "/tags/new", {"tag": "castle"}, 409)["code"] == "tags.exists"
    _post(stocked, "/tags/merge", {"tags": ["foxgirl"], "into": "fox-girl"})
    refused = _post(stocked, "/tags/new", {"tag": "foxgirl"}, 409)
    assert refused["code"] == "tags.is_alias" and refused["params"]["kept"] == "fox-girl"


def _looks(stocked, *groups: tuple[str, list[str], LookWords]):
    """Look groups as the describe step leaves them: who is in each in looks.json, their tags
    the catalog's rows."""
    looks = project_file(stocked.project, "looks")
    looks.write(
        {
            "workflow": None,
            "made": None,
            "groups": [
                {"id": f"g{at}", "summary": summary, "ids": ids}
                for at, (summary, ids, _) in enumerate(groups)
            ],
        }
    )
    with tag_service.writing(stocked.project) as tags:
        for at, (_, _, words) in enumerate(groups):
            tags.set_look(f"g{at}", words)
    return looks


def test_a_look_group_s_tag_follows_a_rename(stocked):
    looks = _looks(stocked, ("fox", stocked.renders, LookWords(tag="castle")))

    _post(stocked, "/tags/rename", {"tag": "castle", "to": "keep"})

    # The group's tag is a row: the file keeps only who is in it.
    assert get_json(stocked.base, "/gallery/looks")["looks"]["groups"][0]["tag"] == "keep"
    assert "tag" not in looks.read()["groups"][0]


def test_a_tag_removed_does_not_come_back_through_a_look(stocked):
    first, second = stocked.renders[:2]
    _post(stocked, "/generate/mark", {"ids": [first], "add_tags": ["look-a", "red"]})
    _post(stocked, "/generate/mark", {"ids": [second], "add_tags": ["look-b"]})
    _looks(
        stocked,
        ("fox", [first], LookWords(tag="look-a", tags=["red"])),
        ("deer", [second], LookWords(tag="look-b", struck=["red"])),
    )

    _post(stocked, "/tags/remove", {"tag": "red"})
    groups = get_json(stocked.base, "/gallery/looks")["looks"]["groups"]
    assert groups[0]["tags"] == [] and groups[1]["struck"] == []
    # The deer look folds into the fox look: its render takes the fox look's tags, not red.
    _post(stocked, "/gallery/looks/merge", {"group": 1, "into": 0})

    images = get_json(stocked.base, "/generate/images.json")["images"]
    assert all("red" not in i["tags"] for i in images)
    assert "look-a" in next(i for i in images if i["id"] == second)["tags"]


def test_a_kept_asset_s_tags_stay_when_it_goes_back_to_review(stocked):
    kept = stocked.renders[1]  # kept and tagged castle in the assets

    _post(stocked, "/assets/state", {"ids": [kept], "state": "to_review"})
    render(stocked, count=1)  # images.json changes, so the next read syncs the rows again

    entries = get_json(stocked.base, "/assets.json?rows=full&q=state:all")["entries"]
    assert "castle" in next(e for e in entries if e["id"] == kept)["tags"]
    images = get_json(stocked.base, "/generate/images.json")["images"]
    assert "castle" in next(i for i in images if i["id"] == kept)["tags"]


def test_a_render_s_tags_are_its_asset_s(stocked):
    render_id = stocked.renders[2]

    _post(stocked, "/generate/mark", {"ids": [render_id], "add_tags": ["Snow Fox"]})

    entries = get_json(stocked.base, "/assets.json?rows=full&q=state:all")["entries"]
    assert next(e for e in entries if e["id"] == render_id)["tags"] == ["fox-girl", "snow fox"]
    _post(stocked, "/assets/mark", {"ids": [render_id], "remove_tags": ["fox-girl"]})
    images = get_json(stocked.base, "/generate/images.json")["images"]
    assert next(i for i in images if i["id"] == render_id)["tags"] == ["snow fox"]
    held = json.loads(project_file(stocked.project, "images").path.read_text(encoding="utf-8"))
    assert all("tags" not in row for row in held)


# ---- describe suggests tags ------------------------------------------------------------------


class TagsComfy(FakeComfyClient):
    answer = "Tags: fox girl, kimono, goblet, red hair, pixelart"


def test_describe_suggests_tags_from_the_game_s_list_first(stocked):
    clients = capture_comfy(stocked, TagsComfy)
    _post(stocked, "/tags/new", {"tag": "robe"})
    _post(stocked, "/tags/new", {"tag": "wine"})
    stocked.fakes.llm = lambda: Answers(json.dumps({"tags": {"kimono": "robe", "goblet": "wine"}}))

    found = _post(stocked, "/tags/suggest", {"render_id": stocked.renders[0]})

    assert found["listed"] == ["fox-girl", "pixelart", "robe", "wine"]
    assert {"word": "kimono", "tag": "robe"} in found["said_as"]
    assert found["new"] == ["red-hair"] and found["sorted_by"] == "writer"
    asked = clients[-1].graphs[-1]["6"]["inputs"]["prompt"]
    assert "fox-girl" in asked and "castle" in asked
    # Nothing is put on the picture.
    image = get_json(stocked.base, "/generate/images.json")["images"][0]
    assert "robe" not in image["tags"]


def test_suggesting_works_by_spelling_alone_without_the_writer(stocked):
    capture_comfy(stocked, TagsComfy)
    assert post_json(stocked.base, "/settings", {"llm_model": ""})[0] == 200
    kept = stocked.renders[1]

    found = _post(stocked, "/tags/suggest", {"library_id": kept})

    assert found["sorted_by"] == "words" and "fox-girl" in found["listed"]
    assert "kimono" in found["new"]


def test_suggesting_asks_for_one_picture(stocked):
    refused = _post(stocked, "/tags/suggest", {}, 400)

    assert refused["code"] == "describe.choose_one"
