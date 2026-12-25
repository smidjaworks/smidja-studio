"""Likeness on held renders: the hand-off sheet's "check they match" (/generate/likeness) and
the gallery's "by look" groups (/gallery/looks), both from the describe pipeline's answers."""

import json
import re

import pytest
from conftest import (
    Answers,
    FakeCompleter,
    MediaComfyClient,
    capture_comfy,
    get_json,
    post_json,
    render,
)

from asset_workbench.features.gallery import looks as looks_store
from asset_workbench.features.gallery.likeness_service import (
    UNPLACED,
    add_to_looks,
    build_add_messages,
    build_group_messages,
    describe_each,
    group_looks,
)
from asset_workbench.model_prompts import render as model_prompt

PICTURE = [
    {"label": "hair", "text": "orange, with an ornament"},
    {"label": "outfit", "text": "red dress"},
]


def _groups(*groups):
    return json.dumps({"groups": [{"pictures": p, "summary": s} for p, s in groups]})


def _said(pictures, summary, name=None, tags=()):
    """A group as group_looks answers it: the writer gave no name or tags unless said."""
    return {"pictures": pictures, "summary": summary, "name": name, "tags": list(tags)}


# ---- group_looks ---------------------------------------------------------------


def test_groups_come_back_counted_from_zero_largest_first():
    answers = Answers(_groups(([4], "eyes closed"), ([1, 2, 3], "red dress, ornament")))

    assert group_looks(answers, [PICTURE] * 4, prompts=model_prompt) == [
        _said([0, 1, 2], "red dress, ornament"),
        _said([3], "eyes closed"),
    ]
    assert "picture 4:\nhair: orange, with an ornament" in answers.messages[1]["content"]
    assert (
        "Poses, expressions" in build_group_messages([PICTURE], prompts=model_prompt)[0]["content"]
    )


def test_a_picture_in_two_groups_stays_in_the_first_and_a_made_up_number_is_dropped():
    answers = Answers(_groups(([1, 2, 9], "a"), (["2", 3, True], "b")))

    assert group_looks(answers, [PICTURE] * 3, prompts=model_prompt) == [
        _said([0, 1], "a"),
        _said([2], "b"),
    ]


def test_pictures_left_out_of_every_group_are_put_together_last():
    groups = group_looks(
        Answers(_groups(([1, 2], "red dress"))), [PICTURE] * 4, prompts=model_prompt
    )

    assert groups[-1] == _said([2, 3], UNPLACED)


@pytest.mark.parametrize(
    "reply", ["not json", json.dumps({"groups": "x"}), _groups(([9], "none real"))]
)
def test_a_reply_without_usable_groups_is_refused(reply):
    with pytest.raises(ValueError):
        group_looks(Answers(reply), [PICTURE] * 3, prompts=model_prompt)


def test_too_few_or_too_many_pictures_are_refused():
    with pytest.raises(ValueError, match="between 3 and 300"):
        group_looks(Answers(_groups(([1], "a"))), [PICTURE] * 2, prompts=model_prompt)
    with pytest.raises(ValueError, match="between 3 and 300"):
        group_looks(Answers(_groups(([1], "a"))), [PICTURE] * 301, prompts=model_prompt)


def test_more_than_32_pictures_are_grouped_in_one_message():
    answers = Answers(_groups((list(range(1, 51)), "red dress"), ([51, 52], "blue cape")))

    groups = group_looks(answers, [PICTURE] * 52, prompts=model_prompt)

    assert groups == [
        _said(list(range(50)), "red dress"),
        _said([50, 51], "blue cape"),
    ]
    assert "picture 52:\n" in answers.messages[1]["content"]


# ---- describing in batches ---------------------------------------------------------


class _Job:
    """A board job as describe_each uses it: the phases and counts it was told, and a stop
    asked once ``stop_after`` pictures are described."""

    def __init__(self, stop_after=None):
        self.phases, self.counted, self.stop_after, self.described = [], [], stop_after, 0

    def should_stop(self):
        return self.stop_after is not None and self.described >= self.stop_after

    def counts(self, done, total=None):
        self.counted.append((done, total))

    def phase(self, name):
        self.phases.append(name)


def _turns(job):
    """A render line turn that describes at once and counts what it described on ``job``."""

    def turn(run, name):
        job.described += 1
        return {"items": [{"label": "name", "text": name}]}

    return turn


def _pictures(count):
    return [(f"r{at}", lambda: (b"", ".png")) for at in range(count)]


def test_any_number_of_pictures_is_described_in_batches_with_the_count_said_as_it_goes():
    job = _Job()

    described = describe_each(
        None, _turns(job), {}, _pictures(70), job, "image", prompts=model_prompt
    )

    assert described is not None and len(described) == 70
    assert described[69] == [{"label": "name", "text": "image 70 of 70"}]
    assert job.phases[0] == "described 0 of 70 (batch 1 of 3)"
    assert "described 32 of 70 (batch 2 of 3)" in job.phases
    assert "described 64 of 70 (batch 3 of 3)" in job.phases
    assert job.phases[-1] == "described 70 of 70" and job.counted[-1] == (70, 70)


def test_a_stop_between_batches_ends_it_and_keeps_what_was_described_for_the_next_run():
    job, cache = _Job(stop_after=32), {}

    described = describe_each(
        None, _turns(job), {}, _pictures(70), job, "image", cache, prompts=model_prompt
    )

    assert described is None
    assert job.described == 32 and len(cache) == 32
    assert not any("batch 2" in phase for phase in job.phases) and job.counted[-1] == (32, 70)

    again = _Job()
    described = describe_each(
        None, _turns(again), {}, _pictures(70), again, "image", cache, prompts=model_prompt
    )
    assert described is not None and len(described) == 70 and again.described == 38


# ---- over HTTP ---------------------------------------------------------------


class _SaysTheSecondIsOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps(
            {"odd": [{"frame": 2, "reason": "eyes closed"}], "agree": "face and outfit"}
        )


class _TwoLooks(FakeCompleter):
    def complete(self, messages):
        return _groups(([1, 3], "red dress"), ([2], "eyes closed"), ([4], "no ornament"))


def _renders(workbench, count=4):
    return [image["id"] for image in render(workbench)[:count]]


def test_the_odd_render_is_named_by_its_id_with_the_reason(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    clients = capture_comfy(workbench)

    status, body = post_json(workbench.base, "/generate/likeness", {"ids": ids})

    assert status == 200, body
    assert body["checked"] == ids and body["agree"] == "face and outfit"
    assert body["odd"] == [{"id": ids[1], "reason": "eyes closed"}]
    assert sum(c.queued for c in clients) == 4
    event = get_json(workbench.base, "/events.json")["events"][0]
    assert (event["kind"], event["scope"], event["checked"], event["odd"]) == (
        "likeness",
        "renders",
        4,
        1,
    )


def test_a_render_described_once_is_not_described_again(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    clients = capture_comfy(workbench)

    post_json(workbench.base, "/generate/likeness", {"ids": ids[:3]})
    workbench.fakes.llm = _TwoLooks
    status, _ = post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert status == 200
    # Three were described by the check; only the fourth is new to the grouping.
    assert sum(c.queued for c in clients) == 4


def test_too_few_renders_or_a_clip_are_refused(workbench):
    ids = _renders(workbench)
    assert post_json(workbench.base, "/generate/likeness", {"ids": ids[:2]})[0] == 400

    workbench.fakes.comfy = MediaComfyClient
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    status, body = post_json(
        workbench.base, "/generate/likeness", {"ids": [*ids[:2], made["images"][-1]["id"]]}
    )
    assert status == 400 and "a video clip, not a picture" in body["message"]


def test_looks_are_grouped_saved_read_back_and_merged(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _TwoLooks

    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert status == 200, body
    groups = body["looks"]["groups"]
    assert [g["ids"] for g in groups] == [[ids[0], ids[2]], [ids[1]], [ids[3]]]
    assert groups[0]["summary"] == "red dress"
    assert (workbench.project / ".asset-workbench" / "looks.json").is_file()
    assert get_json(workbench.base, "/gallery/looks")["looks"]["groups"] == groups

    status, body = post_json(workbench.base, "/gallery/looks/merge", {"group": 2, "into": 0})
    assert status == 200
    assert [g["ids"] for g in body["looks"]["groups"]] == [[ids[0], ids[2], ids[3]], [ids[1]]]
    assert post_json(workbench.base, "/gallery/looks/merge", {"group": 0, "into": 0})[0] == 400


class _HalvesThem(FakeCompleter):
    """Groups the pictures it is sent into a first and a second half, and keeps what it read."""

    read: list[str] = []

    def complete(self, messages):
        count = len(re.findall(r"^picture \d+:$", messages[1]["content"], re.MULTILINE))
        _HalvesThem.read.append(messages[1]["content"])
        half = count // 2
        return _groups(
            (list(range(1, half + 1)), "red dress"), (list(range(half + 1, count + 1)), "cape")
        )


def test_more_than_32_renders_are_described_in_batches_and_grouped_in_one_run(workbench):
    ids = [image["id"] for image in render(workbench, per=5)]
    assert len(ids) == 40
    _HalvesThem.read = []
    workbench.fakes.llm = _HalvesThem
    clients = capture_comfy(workbench)

    status, body = post_json(
        workbench.base, "/gallery/looks", {"ids": ids}, headers={"X-Progress-Id": "lk-40"}
    )

    assert status == 200, body
    assert sum(c.queued for c in clients) == 40
    # One grouping over all forty, not one per batch.
    assert len(_HalvesThem.read) == 1 and "picture 40:\n" in _HalvesThem.read[0]
    groups = body["looks"]["groups"]
    assert [g["ids"] for g in groups] == [ids[:20], ids[20:]]
    assert get_json(workbench.base, "/renders/lk-40")["render"]["label"].startswith(
        "describe · image 40 of 40"
    )


def test_more_renders_than_the_writer_reads_at_once_are_refused(workbench):
    status, body = post_json(
        workbench.base, "/gallery/looks", {"ids": [f"r{at}" for at in range(301)]}
    )

    assert status == 400 and body["code"] == "looks.group_count"
    assert body["params"] == {"low": 3, "high": 300}


def test_no_looks_before_any_grouping(workbench):
    assert get_json(workbench.base, "/gallery/looks") == {"looks": None}


# ---- looks as tags ---------------------------------------------------------------


def _tags(workbench):
    return {i["id"]: i["tags"] for i in get_json(workbench.base, "/generate/images.json")["images"]}


def test_grouping_tags_each_render_with_its_groups_tag_and_the_unplaced_with_none(workbench):
    ids = _renders(workbench, count=5)
    workbench.fakes.llm = _TwoLooks  # 1 and 3 together, 2 alone, 4 alone; 5 left out

    _, body = post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert [g["tag"] for g in body["looks"]["groups"]] == ["look-a", "look-b", "look-c", None]
    tags = _tags(workbench)
    assert tags[ids[0]] == ["look-a"] and tags[ids[2]] == ["look-a"]
    assert tags[ids[1]] == ["look-b"] and tags[ids[3]] == ["look-c"] and tags[ids[4]] == []
    assert {i["id"] for i in body["images"]} == set(ids[:4]) and body["untagged"] == []


def test_grouping_again_takes_the_old_look_tags_off_first(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _TwoLooks
    post_json(workbench.base, "/gallery/looks", {"ids": ids})
    post_json(workbench.base, "/gallery/looks/rename", {"group": 1, "tag": "eyes-closed"})

    class _OneLook(FakeCompleter):
        def complete(self, messages):
            return _groups(([1, 2, 3, 4], "all the same"))

    workbench.fakes.llm = _OneLook
    post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert {tuple(t) for i, t in _tags(workbench).items() if i in ids} == {("look-a",)}


def test_merge_moves_the_tag_and_rename_renames_it_on_the_renders(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _TwoLooks
    post_json(workbench.base, "/gallery/looks", {"ids": ids})

    _, body = post_json(workbench.base, "/gallery/looks/merge", {"group": 1, "into": 0})
    assert _tags(workbench)[ids[1]] == ["look-a"]
    assert [i["id"] for i in body["images"]] == [ids[1]]

    status, body = post_json(
        workbench.base, "/gallery/looks/rename", {"group": 0, "tag": "  Red Dress "}
    )
    assert status == 200 and body["looks"]["groups"][0]["tag"] == "red dress"
    assert all(_tags(workbench)[i] == ["red dress"] for i in (ids[0], ids[1], ids[2]))

    assert (
        post_json(workbench.base, "/gallery/looks/rename", {"group": 1, "tag": "red dress"})[0]
        == 400
    )
    assert (
        post_json(workbench.base, "/gallery/looks/rename", {"group": 1, "tag": "x" * 30})[0] == 400
    )
    assert post_json(workbench.base, "/gallery/looks/rename", {"group": 1, "tag": "   "})[0] == 400


def test_a_render_with_the_most_tags_allowed_is_skipped_and_named(workbench):
    ids = _renders(workbench)
    post_json(
        workbench.base, "/generate/mark", {"ids": [ids[0]], "tags": [f"t{n}" for n in range(12)]}
    )
    workbench.fakes.llm = _TwoLooks

    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert status == 200 and body["untagged"] == [ids[0]]
    assert "look-a" not in _tags(workbench)[ids[0]] and _tags(workbench)[ids[2]] == ["look-a"]


# ---- adding to the looks already made --------------------------------------------

KNOWN = [{"summary": "red dress", "sample": PICTURE}, {"summary": "eyes closed", "sample": []}]


def _adds(*groups):
    return json.dumps(
        {"groups": [{"look": look, "pictures": p, "summary": s} for look, p, s in groups]}
    )


def test_new_pictures_are_filed_under_a_look_or_into_a_new_one_counted_from_zero():
    answers = Answers(_adds((2, [1], ""), (None, [3, 2], "blue cape"), (1, [4], "")))

    assert add_to_looks(answers, KNOWN, [PICTURE] * 4, prompts=model_prompt) == {
        "into": {0: [3], 1: [0]},
        "new": [_said([1, 2], "blue cape")],
        "left": [],
    }
    text = build_add_messages(KNOWN, [PICTURE], prompts=model_prompt)[1]["content"]
    assert "look 1: red dress\nhair: orange" in text and "look 2: eyes closed" in text


def test_a_made_up_look_or_picture_is_dropped_and_what_is_not_placed_is_left():
    answers = Answers(_adds((9, [1], ""), (1, [2, 2, 9], ""), (None, [2], "dup")))

    assert add_to_looks(answers, KNOWN, [PICTURE] * 3, prompts=model_prompt) == {
        "into": {0: [1]},
        "new": [],
        "left": [0, 2],
    }


@pytest.mark.parametrize("reply", ["not json", json.dumps({"groups": "x"}), _adds((1, [9], ""))])
def test_a_reply_that_files_nothing_is_refused(reply):
    with pytest.raises(ValueError, match="writer's model"):
        add_to_looks(Answers(reply), KNOWN, [PICTURE], prompts=model_prompt)


def test_there_must_be_looks_and_a_picture_to_add():
    with pytest.raises(ValueError, match="no looks"):
        add_to_looks(Answers(_adds((1, [1], ""))), [], [PICTURE], prompts=model_prompt)
    with pytest.raises(ValueError, match="between 1 and 300"):
        add_to_looks(Answers(_adds((1, [1], ""))), KNOWN, [], prompts=model_prompt)


def test_added_keeps_the_old_groups_in_place_and_tags_new_ones_with_a_free_tag():
    saved = {
        "groups": [
            {"summary": "red dress", "ids": ["a", "b"], "tag": "look-a"},
            {"summary": "renamed", "ids": ["c"], "tag": "look-c"},
            {"summary": UNPLACED, "ids": ["d", "e"], "tag": None},
        ]
    }

    groups = looks_store.added(
        saved,
        {1: ["d"]},
        [{"summary": "cape", "ids": ["f"]}, {"summary": "hat", "ids": ["g"]}],
        ["h"],
        UNPLACED,
    )

    assert [(g["tag"], g["ids"]) for g in groups] == [
        ("look-a", ["a", "b"]),
        ("look-c", ["c", "d"]),
        ("look-b", ["f"]),
        ("look-d", ["g"]),
        (None, ["e", "h"]),
    ]
    assert saved["groups"][2]["ids"] == ["d", "e"]  # the input is not changed


def test_added_makes_the_unplaced_group_when_there_was_none_and_drops_it_when_emptied():
    saved = {
        "groups": [
            {"summary": "a", "ids": ["a"], "tag": "look-a"},
            {"summary": UNPLACED, "ids": ["b"], "tag": None},
        ]
    }

    assert looks_store.added(saved, {0: ["b"]}, [], [], UNPLACED) == [
        {"summary": "a", "ids": ["a", "b"], "tag": "look-a"}
    ]
    made = looks_store.added({"groups": saved["groups"][:1]}, {}, [], ["x"], UNPLACED)
    assert made[-1] == {"summary": UNPLACED, "ids": ["x"], "tag": None}


class _FilesThem(FakeCompleter):
    """Answers a grouping with three looks, and an adding with one render under look 2, one new look."""

    def complete(self, messages):
        if "The new pictures" in messages[1]["content"]:
            return _adds((2, [1], ""), (None, [2], "blue cape"))
        return _TwoLooks.complete(self, messages)


def test_renders_are_added_to_the_looks_without_regrouping_and_tagged(workbench):
    ids = _renders(workbench, count=8)
    workbench.fakes.llm = _FilesThem
    _, first = post_json(workbench.base, "/gallery/looks", {"ids": ids[:4]})
    before = first["looks"]["groups"]

    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids[4:6], "add": True})

    assert status == 200, body
    groups = body["looks"]["groups"]
    assert [g["ids"] for g in groups] == [
        before[0]["ids"],
        before[1]["ids"] + [ids[4]],
        before[2]["ids"],
        [ids[5]],
    ]
    assert [g["tag"] for g in groups] == ["look-a", "look-b", "look-c", "look-d"]
    assert groups[3]["summary"] == "blue cape" and body["looks"]["made"] == first["looks"]["made"]
    assert {i["id"] for i in body["images"]} == {ids[4], ids[5]}
    tags = _tags(workbench)
    assert tags[ids[4]] == ["look-b"] and tags[ids[5]] == ["look-d"] and tags[ids[0]] == ["look-a"]


def test_looks_changed_while_renders_are_added_keep_the_change(workbench):
    ids = _renders(workbench, count=8)
    workbench.fakes.llm = _FilesThem
    post_json(workbench.base, "/gallery/looks", {"ids": ids[:4]})

    class ChangedMeanwhile(_FilesThem):
        def complete(self, messages):
            renamed, _ = post_json(
                workbench.base, "/gallery/looks/rename", {"group": 0, "tag": "fox"}
            )
            merged, _ = post_json(workbench.base, "/gallery/looks/merge", {"group": 1, "into": 0})
            assert (renamed, merged) == (200, 200)
            return super().complete(messages)

    workbench.fakes.llm = ChangedMeanwhile
    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids[4:6], "add": True})

    assert status == 200, body
    groups = body["looks"]["groups"]
    # The writer filed ids[4] under the look merged away meanwhile: it stays in none.
    assert not any(ids[4] in g["ids"] for g in groups)
    assert groups[0]["tag"] == "fox" and set(groups[0]["ids"]) == {ids[0], ids[1], ids[2]}
    assert any(g["ids"] == [ids[5]] for g in groups)
    tags = _tags(workbench)
    assert tags[ids[0]] == ["fox"] and tags[ids[1]] == ["fox"]
    assert get_json(workbench.base, "/gallery/looks")["looks"]["groups"] == groups


def test_adding_needs_looks_and_renders_not_in_one_already(workbench):
    ids = _renders(workbench, count=4)
    workbench.fakes.llm = _FilesThem

    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids[:2], "add": True})
    assert status == 400 and "nothing is grouped" in body["message"]

    post_json(workbench.base, "/gallery/looks", {"ids": ids})
    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids[:3], "add": True})
    assert status == 400 and "in a look already" in body["message"]


# ---- a look's name and tags (todo canvas 2026-11-16 (2), GB) ------------------------


def test_the_writers_name_and_tags_are_cleaned_capped_and_never_a_look_tag():
    said = ["Red Hair", "red hair", "look-x", 7, "blue robe", "wand", "a", "b", "c", "d"]
    reply = json.dumps(
        {
            "groups": [
                {"pictures": [1, 2, 3], "summary": "a fox", "name": " Fox  Noble ", "tags": said}
            ]
        }
    )

    groups = group_looks(Answers(reply), [PICTURE] * 3, prompts=model_prompt)

    assert groups == [
        _said([0, 1, 2], "a fox", "Fox Noble", ["red hair", "blue robe", "wand", "a", "b", "c"])
    ]


class _TaggedLooks(FakeCompleter):
    """Two looks with tags, the first named; the fourth picture is left out."""

    def complete(self, messages):
        return json.dumps(
            {
                "groups": [
                    {
                        "pictures": [1, 3],
                        "summary": "red dress",
                        "name": "fox noble",
                        "tags": ["red hair", "blue robe", "wine glass"],
                    },
                    {"pictures": [2], "summary": "eyes closed", "tags": ["purple hair"]},
                ]
            }
        )


def _grouped_with_tags(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _TaggedLooks
    _, body = post_json(workbench.base, "/gallery/looks", {"ids": ids})
    return ids, body


def test_grouping_puts_the_look_tag_and_the_writers_tags_on_the_renders(workbench):
    ids, body = _grouped_with_tags(workbench)

    first, second, unplaced = body["looks"]["groups"]
    assert (first["name"], first["tags"], first["struck"]) == (
        "fox noble",
        ["red hair", "blue robe", "wine glass"],
        [],
    )
    assert (second["name"], second["tags"]) == (None, ["purple hair"])
    assert (unplaced["tag"], unplaced["tags"]) == (None, [])
    tags = _tags(workbench)
    assert tags[ids[0]] == ["look-a", "red hair", "blue robe", "wine glass"]
    assert tags[ids[1]] == ["look-b", "purple hair"] and tags[ids[3]] == []


def test_a_strike_and_an_added_tag_change_the_looks_renders_and_the_strike_is_kept(workbench):
    ids, _ = _grouped_with_tags(workbench)

    status, body = post_json(
        workbench.base,
        "/gallery/looks/edit",
        {"group": 0, "tags": ["red hair", "blue robe", "White Tail"], "struck": ["wine glass"]},
    )

    assert status == 200, body
    look = body["looks"]["groups"][0]
    assert (look["tags"], look["struck"]) == (
        ["red hair", "blue robe", "white tail"],
        ["wine glass"],
    )
    assert {i["id"] for i in body["images"]} == {ids[0], ids[2]}
    tags = _tags(workbench)
    assert tags[ids[0]] == ["look-a", "red hair", "blue robe", "white tail"]
    assert tags[ids[1]] == ["look-b", "purple hair"]  # another look is not touched
    assert get_json(workbench.base, "/gallery/looks")["looks"]["groups"][0] == look

    # Taken back: kept again, and no longer struck.
    _, body = post_json(
        workbench.base,
        "/gallery/looks/edit",
        {"group": 0, "tags": ["red hair", "wine glass"], "struck": ["wine glass", "blue robe"]},
    )
    look = body["looks"]["groups"][0]
    assert (look["tags"], look["struck"]) == (["red hair", "wine glass"], ["blue robe"])
    assert _tags(workbench)[ids[2]] == ["look-a", "red hair", "wine glass"]


def test_a_look_is_renamed_without_touching_its_renders_and_a_blank_name_is_the_letter(workbench):
    _grouped_with_tags(workbench)

    _, body = post_json(
        workbench.base, "/gallery/looks/edit", {"group": 1, "name": " Fox  Oracle "}
    )
    assert body["looks"]["groups"][1]["name"] == "Fox Oracle" and body["images"] == []
    assert body["looks"]["groups"][1]["tags"] == ["purple hair"]  # left out, left as it was

    _, body = post_json(workbench.base, "/gallery/looks/edit", {"group": 1, "name": ""})
    assert body["looks"]["groups"][1]["name"] is None


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"group": 0, "tags": ["look-b"]}, "looks.tag_is_a_look"),
        ({"group": 0, "tags": [f"t{n}" for n in range(9)]}, "looks.too_many_tags"),
        ({"group": 0, "name": "x" * 41}, "looks.name_too_long"),
        ({"group": 2, "tags": ["red hair"]}, "looks.unplaced"),
        ({"group": 7, "tags": ["red hair"]}, "looks.no_group"),
        ({"group": 0, "tags": ["x" * 30]}, "tag.too_long"),
    ],
)
def test_a_change_to_a_look_is_refused_with_a_code(workbench, change, code):
    _grouped_with_tags(workbench)

    status, body = post_json(workbench.base, "/gallery/looks/edit", change)

    assert status == 400 and body["code"] == code, body


def test_nothing_grouped_has_no_look_to_change(workbench):
    status, body = post_json(workbench.base, "/gallery/looks/edit", {"group": 0, "name": "a"})
    assert status == 400 and body["code"] == "looks.nothing_grouped"


def test_merging_moves_a_render_onto_the_other_looks_tags(workbench):
    ids, _ = _grouped_with_tags(workbench)

    post_json(workbench.base, "/gallery/looks/merge", {"group": 1, "into": 0})

    assert _tags(workbench)[ids[1]] == ["look-a", "red hair", "blue robe", "wine glass"]


def test_a_look_tag_cannot_be_renamed_to_a_tag_a_look_keeps(workbench):
    _grouped_with_tags(workbench)

    status, body = post_json(
        workbench.base, "/gallery/looks/rename", {"group": 1, "tag": "red hair"}
    )

    assert status == 400 and body["code"] == "looks.tag_taken"


def test_a_render_with_little_room_takes_its_look_tag_first(workbench):
    ids = _renders(workbench)
    post_json(
        workbench.base, "/generate/mark", {"ids": [ids[0]], "tags": [f"t{n}" for n in range(10)]}
    )
    workbench.fakes.llm = _TaggedLooks

    _, body = post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert body["untagged"] == [ids[0]]
    assert _tags(workbench)[ids[0]][10:] == ["look-a", "red hair"]
