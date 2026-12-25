"""The likeness check on pick: each frame of the open set described, then the writer's model
names the frames that do not look like the same character as the rest."""

import json

import pytest
from conftest import Answers, FakeCompleter, capture_comfy, get_json, post_json

from asset_workbench.features.gallery.likeness_service import build_messages, compare
from asset_workbench.model_prompts import render

FRAME = [
    {"label": "hair", "text": "orange, with an ornament"},
    {"label": "outfit", "text": "red dress"},
]


def _odd(*entries, agree="face, outfit and palette"):
    return json.dumps({"odd": [{"frame": f, "reason": r} for f, r in entries], "agree": agree})


def test_the_frame_named_odd_comes_back_counted_from_zero_with_its_reason():
    answers = Answers(_odd((3, "eyes closed, no hair ornament")))

    result = compare(answers, [FRAME] * 4, prompts=render)

    assert result == {
        "odd": [{"frame": 2, "reason": "eyes closed, no hair ornament"}],
        "agree": "face, outfit and palette",
    }


def test_each_frame_is_numbered_from_one_for_the_model_and_pose_is_said_not_to_count():
    messages = build_messages([FRAME, [{"label": "pose", "text": "sitting"}], []], prompts=render)

    assert "pose" in messages[0]["content"] and "expression" in messages[0]["content"]
    assert messages[1]["content"].split("\n\n") == [
        "frame 1:\nhair: orange, with an ornament\noutfit: red dress",
        "frame 2:\npose: sitting",
        "frame 3:\n(nothing)",
    ]


def test_a_frame_named_twice_or_out_of_range_or_not_a_number_is_kept_once_or_dropped():
    answers = Answers(
        _odd(
            (2, "no ornament"),
            (2, "again"),
            (9, "made up"),
            ("x", "?"),
            (True, "?"),
            ("4", "a string number"),
        )
    )

    result = compare(answers, [FRAME] * 5, prompts=render)

    assert [(o["frame"], o["reason"]) for o in result["odd"]] == [
        (1, "no ornament"),
        (3, "a string number"),
    ]


def test_frames_that_all_agree_come_back_with_none_odd():
    assert compare(Answers(_odd()), [FRAME] * 3, prompts=render)["odd"] == []


def test_a_reply_that_is_not_the_json_asked_for_is_refused_rather_than_guessed_at():
    with pytest.raises(ValueError, match="requested format"):
        compare(Answers("Frame 3 looks a bit off to me."), [FRAME] * 3, prompts=render)


def test_most_frames_called_odd_is_refused_since_there_is_no_common_look():
    with pytest.raises(ValueError, match="most frames odd"):
        compare(Answers(_odd((1, "a"), (2, "b"))), [FRAME] * 3, prompts=render)


@pytest.mark.parametrize("frames", [[FRAME] * 2, [FRAME] * 33, [[], [], []]])
def test_too_few_too_many_or_empty_descriptions_are_refused(frames):
    with pytest.raises(ValueError):
        compare(Answers(_odd()), frames, prompts=render)


# ---- over HTTP ---------------------------------------------------------------


class _SaysTheSecondIsOdd(FakeCompleter):
    def complete(self, messages):
        return _odd((2, "eyes closed"), agree="face and outfit")


def _set_of(workbench, count=4):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:count]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})


def test_every_frame_is_described_and_the_odd_one_is_named_with_its_file(workbench):
    _set_of(workbench)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    clients = capture_comfy(workbench)

    status, body = post_json(workbench.base, "/build/likeness", {})

    assert status == 200, body
    names = [f["name"] for f in get_json(workbench.base, "/build/pick/frames.json")["frames"]]
    assert body["checked"] == [0, 1, 2, 3] and body["agree"] == "face and outfit"
    assert body["odd"] == [{"index": 1, "name": names[1], "reason": "eyes closed"}]
    assert sum(c.queued for c in clients) == 4
    event = get_json(workbench.base, "/events.json")["events"][0]
    assert (event["kind"], event["set"], event["checked"], event["odd"]) == (
        "likeness",
        "deer-walk",
        4,
        1,
    )


def test_a_set_opened_while_it_runs_is_not_the_one_the_log_names(workbench):
    _set_of(workbench)
    other = get_json(workbench.base, "/generate/images.json")["images"][:3]
    ids = [image["id"] for image in other]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "fox"})
    post_json(workbench.base, "/build/frames/open", {"name": "deer-walk"})

    class OpensAnother(_SaysTheSecondIsOdd):
        def complete(self, messages):
            post_json(workbench.base, "/build/frames/open", {"name": "fox"})
            return super().complete(messages)

    workbench.fakes.llm = OpensAnother
    capture_comfy(workbench)

    status, body = post_json(workbench.base, "/build/likeness", {})

    assert status == 200 and body["checked"] == [0, 1, 2, 3], body
    events = get_json(workbench.base, "/events.json")["events"]
    assert next(e for e in events if e["kind"] == "likeness")["set"] == "deer-walk"


def test_only_the_frames_asked_for_are_described_and_the_answer_names_them_by_their_own_number(
    workbench,
):
    _set_of(workbench, count=5)
    workbench.fakes.llm = _SaysTheSecondIsOdd
    clients = capture_comfy(workbench)

    status, body = post_json(workbench.base, "/build/likeness", {"indices": [4, 0, 2]})

    assert status == 200, body
    assert body["checked"] == [0, 2, 4] and [o["index"] for o in body["odd"]] == [2]
    assert sum(c.queued for c in clients) == 3


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"indices": [0, 1]}, "between 3 and 32"),
        ({"indices": [0, 1, 9]}, "not in the set"),
        ({"workflow": "project:gone.json"}, "no describe pipeline named project:gone.json"),
    ],
)
def test_a_check_that_cannot_run_says_why(workbench, body, expected):
    _set_of(workbench)

    status, answer = post_json(workbench.base, "/build/likeness", body)

    assert status == 400 and expected in answer["message"]


def test_a_check_with_no_set_open_is_refused(workbench):
    status, answer = post_json(workbench.base, "/build/likeness", {})

    assert (status, answer["code"]) == (409, "frameset.none_open")
