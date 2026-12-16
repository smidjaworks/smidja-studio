import copy
import json

import pytest

from comfy_batch.client import ComfyError
from comfy_batch.enhance import (
    READER,
    SHORT,
    SHORT_TRIES,
    enhancer_graph,
    write_prompt,
    written_text,
)

# The shape of ComfyUI's Qwen-Image 2.1 edit template, cut to what matters here.
EDIT = {
    "1": {"class_type": "LoadImage", "inputs": {"image": "saved.png"}},
    "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "enhancer.safetensors"}},
    "3": {
        "class_type": "TextGenerate",
        "inputs": {
            "prompt": "Replace costumes",
            "thinking": True,
            "max_length": 16256,
            "sampling_mode.seed": 1,
            "clip": ["2", 0],
            "image": ["1", 0],
        },
    },
    "4": {
        "class_type": "ComfySwitchNode",
        "inputs": {"switch": True, "on_false": "Replace costumes", "on_true": ["3", 0]},
    },
    "5": {"class_type": "PreviewAny", "inputs": {"source": ["4", 0]}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": ["5", 0]}},
    "7": {
        "class_type": "KSampler",
        "inputs": {"seed": 1, "positive": ["6", 0], "latent_image": ["8", 0]},
    },
    "8": {"class_type": "EmptyLatentImage", "inputs": {"width": 64, "height": 64}},
    "9": {"class_type": "SaveImage", "inputs": {"images": ["7", 0]}},
}


class Writer:
    """A ComfyUI that answers each graph queued with the next of ``answers``."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.graphs = []

    def queue(self, graph):
        self.graphs.append(copy.deepcopy(graph))
        return "job"

    def await_prompt(self, prompt_id, on_node=None):
        return {"outputs": {READER: {"text": [self.answers.pop(0)]}}}


def test_the_part_that_writes_holds_the_enhancer_and_what_feeds_it_only():
    before = copy.deepcopy(EDIT)
    part = enhancer_graph(EDIT)
    assert set(part) == {"1", "2", "3", READER}
    assert part[READER] == {"class_type": "PreviewAny", "inputs": {"source": ["3", 0]}}
    assert before == EDIT


def test_a_graph_with_no_enhancer_has_no_such_part():
    plain = copy.deepcopy(EDIT)
    plain["6"]["inputs"]["text"] = "a fox"
    assert enhancer_graph(plain) is None
    with pytest.raises(ValueError, match="no prompt enhancer"):
        write_prompt(Writer(), plain, "make it blue")


def test_an_enhancer_that_is_no_text_model_is_not_run():
    other = copy.deepcopy(EDIT)
    other["3"]["class_type"] = "SomeEnhancer"
    assert enhancer_graph(other) is None


def test_it_is_asked_with_the_words_the_picture_and_no_thinking():
    client = Writer('{"edit_instruction": "Recolour the dress to blue."}')
    written = write_prompt(client, EDIT, "make it blue", images={"1": "fox.png"}, seed=7)
    assert written == "Recolour the dress to blue."
    [sent] = client.graphs
    assert sent["1"]["inputs"]["image"] == "fox.png"
    inputs = sent["3"]["inputs"]
    assert (inputs["prompt"], inputs["thinking"], inputs["sampling_mode.seed"]) == (
        "make it blue",
        False,
        7,
    )


def _asked(client, name):
    return [graph["3"]["inputs"][name] for graph in client.graphs]


DESCRIBED = "</think>\n\nThe picture shows a fox. " * 80
CUT = '</think>\n\n{"edit_instruction": "Make the'
BABBLE = "</think>\n\n" + '" a the, a " the a ' * 60


def test_an_answer_that_is_no_prompt_is_asked_again_with_another_seed():
    client = Writer(DESCRIBED, BABBLE, "Make the dress blue.")
    assert write_prompt(client, EDIT, "make it blue", seed=7) == "Make the dress blue."
    assert _asked(client, "sampling_mode.seed") == [7, 8, 9]
    assert _asked(client, "max_length") == [SHORT] * 3
    assert _asked(client, "thinking") == [False] * 3


def test_when_no_short_answer_is_one_it_thinks_first_with_all_the_room_of_the_graph():
    client = Writer(
        CUT,
        "</think>\n\n",
        *[CUT] * (SHORT_TRIES - 2),
        "<think>blue, then</think>Make the dress blue.",
    )
    assert write_prompt(client, EDIT, "make it blue", seed=7) == "Make the dress blue."
    assert _asked(client, "thinking") == [False] * SHORT_TRIES + [True]
    assert _asked(client, "max_length") == [SHORT] * SHORT_TRIES + [16256]


def test_without_a_seed_to_change_it_is_asked_once_before_it_thinks():
    client = Writer("", "Make the dress blue.")
    assert write_prompt(client, EDIT, "make it blue") == "Make the dress blue."
    assert _asked(client, "thinking") == [False, True]


def test_nothing_twice_is_an_error():
    with pytest.raises(ComfyError, match="wrote nothing"):
        write_prompt(Writer("", ""), EDIT, "make it blue")


@pytest.mark.parametrize(
    ("raw", "written"),
    [
        ("Make the dress blue.", "Make the dress blue."),
        ('{"edit_instruction": "Make it blue."}', "Make it blue."),
        ('```json\n{"prompt": "Make it blue."}\n```', "Make it blue."),
        # As the Qwen enhancer answered on ComfyUI 0.38, its keys differing from run to run.
        (
            "</think>\n\n"
            + json.dumps(
                {
                    "action": "modify",
                    "target": "the dress",
                    "change": "recolor the dress to blue",
                    "details": "Change the color of the dress to a vivid blue.",
                }
            ),
            "modify the dress. recolor the dress to blue."
            " Change the color of the dress to a vivid blue.",
        ),
        (
            '{"action": "Change the dress to blue, keep the folds.", "status": "success"}',
            "Change the dress to blue, keep the folds.",
        ),
        (
            '{"steps": ["Make the dress blue.", "Keep the hair as it is."]}',
            "Make the dress blue. Keep the hair as it is.",
        ),
        (
            '{"target": "the red dress of the fox girl", "change": "change the color to blue"}',
            "change the color to blue.",
        ),
        (
            '{"type": "change", "value": {"object": "the dress worn by the girl",'
            ' "details": "recolour the dress to blue"}}',
            "recolour the dress to blue.",
        ),
        (
            '{"image": "Picture 1", "object": {"details": "add a staff in her hand"}}',
            "add a staff in her hand.",
        ),
        (
            '{"action": "remove", "target": "the large fox tail", "fill": "fill the gap with'
            ' white"}',
            "remove the large fox tail. fill the gap with white.",
        ),
        # Having answered, it babbles on; or it starts over after JSON it got wrong.
        (
            '{"action": "remove", "details": "Remove the fox tail."}\n\n" " " the tail" " "',
            "Remove the fox tail.",
        ),
        (
            '{"element": a staff", "position": "x"} "\n{"details": "Add a staff in her hand."}',
            "Add a staff in her hand.",
        ),
        ('{"action": "recolour", "colour": "deep blue"}', "deep blue"),
        # Cut short, it is no JSON: kept as it came.
        ('{"edit_instruction": "Make it', '{"edit_instruction": "Make it'),
        ("<think>never ended", ""),
    ],
)
def test_the_answer_is_read_as_plain_words(raw, written):
    assert written_text(raw) == written
