"""Likeness on held renders: the hand-off sheet's "check they match" (/generate/likeness) and
the gallery's "by look" groups (/gallery/looks), both from the describe pipeline's answers."""

import json

import pytest
from conftest import FakeComfyClient, FakeCompleter, MediaComfyClient, get_json, post_json

from asset_workbench.services.likeness_service import UNPLACED, build_group_messages, group_looks

PICTURE = [{"label": "hair", "text": "orange, with an ornament"}, {"label": "outfit", "text": "red dress"}]


class _Answers(FakeCompleter):
    def __init__(self, reply):
        self.reply = reply
        self.messages = None

    def complete(self, messages):
        self.messages = messages
        return self.reply


def _groups(*groups):
    return json.dumps({"groups": [{"pictures": p, "summary": s} for p, s in groups]})


# ---- group_looks ---------------------------------------------------------------


def test_groups_come_back_counted_from_zero_largest_first():
    answers = _Answers(_groups(([4], "eyes closed"), ([1, 2, 3], "red dress, ornament")))

    assert group_looks(answers, [PICTURE] * 4) == [
        {"pictures": [0, 1, 2], "summary": "red dress, ornament"},
        {"pictures": [3], "summary": "eyes closed"},
    ]
    assert "picture 4:\nhair: orange, with an ornament" in answers.messages[1]["content"]
    assert "Poses, expressions" in build_group_messages([PICTURE])[0]["content"]


def test_a_picture_in_two_groups_stays_in_the_first_and_a_made_up_number_is_dropped():
    answers = _Answers(_groups(([1, 2, 9], "a"), (["2", 3, True], "b")))

    assert group_looks(answers, [PICTURE] * 3) == [
        {"pictures": [0, 1], "summary": "a"},
        {"pictures": [2], "summary": "b"},
    ]


def test_pictures_left_out_of_every_group_are_put_together_last():
    groups = group_looks(_Answers(_groups(([1, 2], "red dress"))), [PICTURE] * 4)

    assert groups[-1] == {"pictures": [2, 3], "summary": UNPLACED}


@pytest.mark.parametrize("reply", ["not json", json.dumps({"groups": "x"}), _groups(([9], "none real"))])
def test_a_reply_without_usable_groups_is_refused(reply):
    with pytest.raises(ValueError):
        group_looks(_Answers(reply), [PICTURE] * 3)


def test_too_few_pictures_are_refused():
    with pytest.raises(ValueError, match="between 3 and 32"):
        group_looks(_Answers(_groups(([1], "a"))), [PICTURE] * 2)


# ---- over HTTP ---------------------------------------------------------------


class _SaysTheSecondIsOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps({"odd": [{"frame": 2, "reason": "eyes closed"}], "agree": "face and outfit"})


class _TwoLooks(FakeCompleter):
    def complete(self, messages):
        return _groups(([1, 3], "red dress"), ([2], "eyes closed"), ([4], "no ornament"))


def _renders(workbench, count=4):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in rendered["images"][:count]]


def _counting(workbench):
    clients = []

    def make():
        clients.append(FakeComfyClient())
        return clients[-1]

    workbench.fakes.comfy = make
    return clients


def test_the_odd_render_is_named_by_its_id_with_the_reason(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    clients = _counting(workbench)

    status, body = post_json(workbench.base, "/generate/likeness", {"ids": ids})

    assert status == 200, body
    assert body["checked"] == ids and body["agree"] == "face and outfit"
    assert body["odd"] == [{"id": ids[1], "reason": "eyes closed"}]
    assert sum(c.queued for c in clients) == 4
    event = get_json(workbench.base, "/events.json")["events"][0]
    assert (event["kind"], event["scope"], event["checked"], event["odd"]) == ("likeness", "renders", 4, 1)


def test_a_render_described_once_is_not_described_again(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    clients = _counting(workbench)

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
    status, body = post_json(workbench.base, "/generate/likeness", {"ids": ids[:2] + [made["images"][-1]["id"]]})
    assert status == 400 and "a video clip, not a picture" in body["error"]


def test_looks_are_grouped_saved_read_back_and_merged(workbench):
    ids = _renders(workbench)
    workbench.fakes.llm = _TwoLooks

    status, body = post_json(workbench.base, "/gallery/looks", {"ids": ids})

    assert status == 200, body
    groups = body["looks"]["groups"]
    assert [g["ids"] for g in groups] == [[ids[0], ids[2]], [ids[1]], [ids[3]]]
    assert groups[0]["summary"] == "red dress"
    assert (workbench.project / "looks.json").is_file()
    assert get_json(workbench.base, "/gallery/looks")["looks"]["groups"] == groups

    status, body = post_json(workbench.base, "/gallery/looks/merge", {"group": 2, "into": 0})
    assert status == 200
    assert [g["ids"] for g in body["looks"]["groups"]] == [[ids[0], ids[2], ids[3]], [ids[1]]]
    assert post_json(workbench.base, "/gallery/looks/merge", {"group": 0, "into": 0})[0] == 400


def test_no_looks_before_any_grouping(workbench):
    assert get_json(workbench.base, "/gallery/looks") == {"looks": None}
