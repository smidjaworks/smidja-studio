"""Ask a workflow's own prompt enhancer for the prompt it would write, without rendering.

An edit workflow may have an LLM rewrite the words before the sampler sees them
(:func:`~comfy_batch.workflow.find_prompt_enhancer`). The part of the graph that writes is a
small graph of its own: the enhancer, what feeds it, and a ``PreviewAny`` to read its text from.
Running only that says what the render would be asked, in the time of one answer.
"""

from __future__ import annotations

import copy
import json
import re

from .client import ComfyClient, ComfyError, collect_text
from .describe import TEXT_CLASSES, find_text_node
from .workflow import auto_map, find_prompt_enhancer

# The node the written prompt is read from; a name no exported graph uses.
READER = "written-prompt"
# A written prompt is some 100 to 250 tokens. Not thinking, Qwen's enhancer writes one in seconds, but
# about one answer in three is no prompt: it describes the picture, babbles, or never closes its
# JSON. So it gets room for a prompt and no more, and is asked again with another seed.
SHORT = 640
SHORT_TRIES = 5
# A token of English is above four characters: an answer this long in them used all its room.
_CHARS_PER_TOKEN = 3
# Babble repeats a handful of words; a prompt says each little more than twice.
_BABBLE_WORDS = 60
_BABBLE_SHARE = 0.35
# Keys whose value is the whole prompt, when an answer comes as JSON.
_WHOLE = (
    "edit_instruction",
    "rewritten_prompt",
    "enhanced_prompt",
    "prompt",
    "instruction",
    "rewritten",
)
# Keys that name what is changed: said with the "action" they go with ("remove the tail"), else left
# out, since the rest says it.
_TARGETS = ("target", "object", "element", "subject")
# Keys whose value is no part of the prompt.
_LABELS = (*_TARGETS, "region", "status", "type", "image_id")
# A value of fewer words is a label ("modify", "the dress", "success"), not part of the prompt.
_MIN_WORDS = 4
_THOUGHT = re.compile(r"<think>.*?</think>", re.DOTALL)
# Where a JSON answer may start: the model goes on after one, or starts over on a new line.
_OPENING = re.compile(r"^\s*(?=[{\[])", re.MULTILINE)
_FENCE = re.compile(r"^```\w*\s*\n(.*?)\n?```$", re.DOTALL)


def enhancer_graph(graph: dict) -> dict | None:
    """The part of ``graph`` that writes the prompt, read by a ``PreviewAny``; ``None`` when it
    has no enhancer, or one that is not a Generate Text node. ``graph`` is left as it is."""
    try:
        found = find_prompt_enhancer(graph, auto_map(graph))
    except ValueError:
        return None
    if found is None:
        return None
    through = "on_false" if found["text"] == "on_true" else "on_true"
    link = graph[found["node"]]["inputs"][through]
    kept: dict[str, dict] = {}
    waiting = [str(link[0])]
    while waiting:
        node_id = waiting.pop()
        if node_id in kept or node_id not in graph:
            continue
        kept[node_id] = copy.deepcopy(graph[node_id])
        for value in kept[node_id].get("inputs", {}).values():
            if isinstance(value, list) and len(value) == 2 and str(value[0]) in graph:
                waiting.append(str(value[0]))
    if not any(node.get("class_type") in TEXT_CLASSES for node in kept.values()):
        return None
    kept[READER] = {"class_type": "PreviewAny", "inputs": {"source": list(link)}}
    return kept


def write_prompt(
    client: ComfyClient,
    graph: dict,
    instruction: str,
    *,
    images: dict[str, str] | None = None,
    seed: int | None = None,
    on_node=None,
) -> str:
    """The prompt ``graph``'s enhancer writes from ``instruction``, as plain words.

    ``images`` names an uploaded picture per ``LoadImage`` node. The model is asked not to think
    first and given room for one prompt, which takes a fraction of the time; an answer that is no
    prompt is asked again with the next ``seed``. When none is, it is asked once more to think
    first, with all the room the graph gives.
    """
    part = _asking(graph, instruction, images or {})
    inputs = part[find_text_node(part)]["inputs"]
    room = inputs.get("max_length")

    def ask(at: int, *, thinking: bool) -> str:
        if isinstance(inputs.get("thinking"), bool):
            inputs["thinking"] = thinking
        if isinstance(room, int):
            inputs["max_length"] = room if thinking else min(room, SHORT)
        if seed is not None and isinstance(inputs.get("sampling_mode.seed"), int):
            inputs["sampling_mode.seed"] = seed + at
        entry = client.await_prompt(client.queue(part), on_node=on_node)
        return "\n".join(collect_text(entry))

    # Without a seed to change, asking the same again would answer the same.
    for at in range(SHORT_TRIES if seed is not None else 1):
        raw = ask(at, thinking=False)
        if _is_prompt(raw):
            return written_text(raw)
    text = written_text(ask(SHORT_TRIES, thinking=True))
    if not text:
        raise ComfyError("ComfyUI finished but the prompt enhancer wrote nothing")
    return text


def _asking(graph: dict, instruction: str, images: dict[str, str]) -> dict:
    """The part of ``graph`` that writes, with the words and the pictures in."""
    part = enhancer_graph(graph)
    if part is None:
        raise ValueError("the workflow has no prompt enhancer to write with")
    for node in images.keys() & part.keys():
        part[node]["inputs"]["image"] = images[node]
    where = auto_map(graph)
    part[where.positive]["inputs"][where.positive_widget] = instruction
    return part


def _is_prompt(raw: str) -> bool:
    """Whether a short answer holds a whole prompt: JSON that closes, or prose that is not cut off
    and not babble."""
    answer = _answer(raw)
    words = (_from_json(answer) or answer).lower().split()
    if len(words) < _MIN_WORDS:
        return False
    if _from_json(answer):
        return True
    if len(raw) >= SHORT * _CHARS_PER_TOKEN or answer.startswith(("{", "[", "```")):
        return False
    return len(words) < _BABBLE_WORDS or len(set(words)) / len(words) >= _BABBLE_SHARE


def written_text(raw: str) -> str:
    """An enhancer's answer as the prompt alone: what it thought, a code fence, the JSON around it
    and what follows that taken off. What cannot be read as JSON is kept as it came."""
    answer = _answer(raw)
    return _from_json(answer) or answer


def _answer(raw: str) -> str:
    """What an enhancer answered, without its thoughts and the fence around it."""
    text = _THOUGHT.sub("", raw)
    # With thinking off the model may still close a thought it never opened; one left open is
    # all thought and no answer.
    text = text.rpartition("</think>")[2].partition("<think>")[0].strip()
    fenced = _FENCE.match(text)
    return fenced[1].strip() if fenced else text


def _from_json(text: str) -> str:
    """The prompt in the first whole JSON value of an answer that starts as one; "" without."""
    if not text.startswith(("{", "[")):
        return ""
    # A model writes a raw newline inside a string now and then.
    decoder = json.JSONDecoder(strict=False)
    for opening in _OPENING.finditer(text):
        try:
            answer, _ = decoder.raw_decode(text, opening.end())
        except ValueError:
            continue
        return _words(answer)
    return ""


def _words(answer: object) -> str:
    """The prompt in a JSON answer, whose keys differ from one answer to the next: the key that
    names it, else every value that is a sentence, in order, each once."""
    if isinstance(answer, dict):
        for key in _WHOLE:
            value = answer.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    every = _strings(answer)
    sentences = _sentences(_strings(answer, _LABELS)) or _sentences(every)
    sentences = [*_lead(answer, sentences), *sentences]
    if not sentences:
        return max(every, key=len, default="").strip()
    return " ".join(
        value if value.endswith((".", "!", "?", "。")) else f"{value}."
        for value in dict.fromkeys(sentences)
    )


def _lead(answer: object, sentences: list[str]) -> list[str]:
    """ "remove the tail", of an answer whose action and what it acts on stand apart, unless a
    sentence of it says the action already."""
    if not isinstance(answer, dict):
        return []
    action = answer.get("action")
    target = next((answer[key] for key in _TARGETS if isinstance(answer.get(key), str)), None)
    if not isinstance(action, str) or not target or len(action.split()) >= _MIN_WORDS:
        return []
    if any(text.lower().startswith(action.strip().lower()) for text in sentences):
        return []
    return [f"{action.strip()} {target.strip()}"]


def _sentences(texts: list[str]) -> list[str]:
    return [text.strip() for text in texts if len(text.split()) >= _MIN_WORDS]


def _strings(answer: object, without: tuple[str, ...] = ()) -> list[str]:
    """Every text in a JSON answer, in order, but for a text under a key of ``without``."""
    if isinstance(answer, str):
        return [answer]
    if isinstance(answer, dict):
        kept = [v for k, v in answer.items() if k not in without or not isinstance(v, str)]
        return [text for value in kept for text in _strings(value, without)]
    if isinstance(answer, list):
        return [text for value in answer for text in _strings(value, without)]
    return []
