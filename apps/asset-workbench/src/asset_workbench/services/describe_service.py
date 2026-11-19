"""Ask a vision model what is in a picture, and turn the answer into prompt material.

The question is the user's: a few built-in presets are starting points, and the
user's own are kept in ``describe_presets.json`` beside the prompt library. The
answer is split into ``label: text`` characteristics so the page can offer them as
chips, each tagged with where it belongs (the anchor, or the rules every prompt
follows). A model that ignores the format still gets something usable: the whole
answer as one block, flagged as prose.
"""

from __future__ import annotations

import re
import threading
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from comfy_batch import describe_workflow_ok, load_workflow
from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import JsonFile

from ..jobs.comfy_turn import node_phase
from ..model_prompts import render

if TYPE_CHECKING:
    from ..studio import Studio
    from .comfy_service import ComfyService, StoppableClient
    from .progress import Job
    from .settings_service import SettingsService

MAX_INSTRUCTION = 4000
MAX_NAME = 60

# What each "detail" level allows the model to say, in tokens.
DETAIL_TOKENS = {"short": 160, "normal": 512, "long": 1024}
SHAPES = ("labelled", "free")

# The built-in presets: their names are the page's, their questions the model prompts
# ``describe.preset.<id>``. A person's edit of one is kept in ``describe_presets.json``.
# id: (the page's name, the model prompt that asks it); ids spelled whole, so a test sees each used.
_BUILTINS = {
    "all": ("All details", "describe.preset.all"),
    "style": ("Style only", "describe.preset.style"),
    "subject": ("Subject only", "describe.preset.subject"),
    "colours": ("Colours", "describe.preset.colours"),
    "outfit": ("Outfit & gear", "describe.preset.outfit"),
}
BUILTIN_IDS = frozenset(_BUILTINS)


def labelled_suffix() -> str:
    """Appended to a question in "labelled lines" mode, so the answer can be split (the model
    prompt ``describe.labelled``, locked: the split depends on it)."""
    return render("describe.labelled")


def builtin_presets() -> list[dict]:
    """The built-in presets, their questions read on every call: an edit of a
    ``describe.preset.*`` model prompt in settings is used from the next one."""
    return [
        {"id": key, "name": name, "text": render(prompt_id)}
        for key, (name, prompt_id) in _BUILTINS.items()
    ]


# Labels that say how a thing is drawn belong with the rules every prompt follows;
# everything else describes the subject and goes to the anchor.
RULE_LABELS = frozenset(
    {
        "style",
        "art style",
        "palette",
        "colors",
        "colours",
        "color",
        "colour",
        "lighting",
        "light",
        "line work",
        "linework",
        "lines",
        "shading",
        "rendering",
        "medium",
        "camera",
        "angle",
        "perspective",
        "composition",
        "background",
        "resolution",
        "tile size",
        "mood",
    }
)

_LINE = re.compile(
    r"^\s*(?:[-*•]+\s*|\d+[.)]\s*|#+\s*)?\**\s*([A-Za-z][A-Za-z0-9 /&'_-]{0,40}?)\s*\**\s*:\s*\**\s*(\S.*)$"
)


def parse_characteristics(text: str) -> dict:
    """``{"items": [{label, text, target}], "prose": bool}`` from a model's answer.

    A line ``label: text`` starts an item; an unlabelled line after one continues it.
    With no labelled line at all the answer is one ``description`` item and ``prose``
    is set, so the page can say the model did not follow the format.
    """
    items: list[dict] = []
    for raw in text.splitlines():
        line = raw.strip().strip("*").strip()
        # Models often wrap the answer in a code fence (seen from the Qwen3-VL starter on a
        # real ComfyUI); the fence lines are not content and must not stick to a line's text.
        if not line or line.startswith("```"):
            continue
        match = _LINE.match(raw)
        if match:
            label = " ".join(match.group(1).lower().split())
        if match and len(label.split()) <= 4:
            items.append({"label": label, "text": match.group(2).strip().strip("*").strip()})
        elif items:  # also a sentence with a colon in it, which is not a label
            items[-1]["text"] += " " + line
    for item in items:
        item["target"] = "rules" if item["label"] in RULE_LABELS else "anchor"
    if not items:
        whole = " ".join(text.split())
        return {
            "items": [{"label": "description", "text": whole, "target": "anchor"}] if whole else [],
            "prose": bool(whole),
        }
    return {"items": items, "prose": False}


def build_instruction(text: str, shape: str) -> str:
    """The question as sent: the user's words, plus the format request in labelled mode."""
    text = text.strip()
    if not text:
        raise Invalid("describe.no_question", "write what the model should look for")
    if len(text) > MAX_INSTRUCTION:
        raise Invalid(
            "describe.question_too_long",
            "the question is longer than {max} characters",
            max=MAX_INSTRUCTION,
        )
    if shape not in SHAPES:
        raise Invalid(
            "describe.shape_unknown", "shape must be one of {allowed}", allowed=", ".join(SHAPES)
        )
    return f"{text}\n\n{labelled_suffix()}" if shape == "labelled" else text


class DescribeService:
    """The question presets, and running one against a picture."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file = JsonFile(path, list)
        self._lock = threading.Lock()

    def presets(self) -> list[dict]:
        """Built-ins first (with the user's edit of one applied), then the user's own."""
        stored = self._stored()
        by_id = {e["id"]: e for e in stored}
        builtin_ids = BUILTIN_IDS
        listed = [
            {
                **b,
                "builtin": True,
                "edited": b["id"] in by_id,
                **(
                    {"name": by_id[b["id"]]["name"], "text": by_id[b["id"]]["text"]}
                    if b["id"] in by_id
                    else {}
                ),
            }
            for b in builtin_presets()
        ]
        listed += [
            {"id": e["id"], "name": e["name"], "text": e["text"], "builtin": False, "edited": False}
            for e in stored
            if e["id"] not in builtin_ids
        ]
        return listed

    def question(self, preset_id: str = "all") -> str:
        """A preset's question as the person edited it ("all details" by default); the first
        built-in's when there is no such preset (built-ins are always listed, so seldom)."""
        preset = next((p for p in self.presets() if p["id"] == preset_id), None)
        return (preset or builtin_presets()[0])["text"]

    def _stored(self) -> list[dict[str, str]]:
        """The presets in the file that are whole (an id, a name, a text); anything else is
        passed over, and left out when the file is next written."""
        stored: list[dict[str, str]] = []
        for raw in self._file.read():
            if not isinstance(raw, dict):
                continue
            entry = {k: raw.get(k) for k in ("id", "name", "text")}
            if all(isinstance(v, str) for v in entry.values()):
                stored.append({k: str(v) for k, v in entry.items()})
        return stored

    def save_preset(self, name: str, text: str, preset_id: str | None = None) -> dict:
        """Add a preset of the user's own, or change one (a built-in keeps its id)."""
        name, text = " ".join(name.split()), text.strip()
        if not name:
            raise Invalid("describe.preset_no_name", "give the preset a name")
        if len(name) > MAX_NAME:
            raise Invalid(
                "describe.preset_name_too_long",
                "a preset name is at most {max} characters",
                max=MAX_NAME,
            )
        build_instruction(text, "free")  # the same checks as a run
        with self._lock:
            current = self._stored()
            if preset_id is None:
                preset_id = uuid.uuid4().hex[:12]
            elif preset_id not in BUILTIN_IDS and not any(
                e.get("id") == preset_id for e in current
            ):
                raise Missing("describe.preset_missing", "no such preset")
            entry = {"id": preset_id, "name": name, "text": text}
            kept = [e for e in current if e.get("id") != preset_id]
            self._file.write([*kept, entry])
        return entry

    def remove_preset(self, preset_id: str) -> None:
        """Delete a preset of the user's; for a built-in, forget the edit (reset it)."""
        with self._lock:
            current = self._stored()
            if not any(e.get("id") == preset_id for e in current):
                if preset_id in BUILTIN_IDS:
                    return  # nothing edited, nothing to reset
                raise Missing("describe.preset_missing", "no such preset")
            self._file.write([e for e in current if e.get("id") != preset_id])

    def describe(
        self,
        client,
        graph: dict,
        data: bytes,
        filename: str,
        question: str,
        *,
        shape: str = "labelled",
        detail: str = "normal",
        temperature: float = 0.7,
        on_node=None,
    ) -> dict:
        """Run the picture through the workflow; ``{raw, items, prose, instruction}``."""
        from comfy_batch import describe_image

        if detail not in DETAIL_TOKENS:
            raise Invalid(
                "describe.detail_unknown",
                "detail must be one of {allowed}",
                allowed=", ".join(DETAIL_TOKENS),
            )
        if not 0 <= temperature <= 2:
            raise Invalid(
                "describe.temperature_range",
                "temperature must be between {low} and {high}",
                low=0,
                high=2,
            )
        instruction = build_instruction(question, shape)
        raw = describe_image(
            client,
            graph,
            data,
            filename,
            instruction,
            temperature=temperature,
            max_length=DETAIL_TOKENS[detail],
            on_node=on_node,
        )
        return {"raw": raw, "instruction": instruction, **parse_characteristics(raw)}

    def turn(
        self,
        graph: dict[str, object],
        data: bytes,
        filename: str,
        question: str,
        *,
        shape: str = "labelled",
        detail: str = "normal",
        temperature: float = 0.7,
    ) -> Callable[[StoppableClient, Job], dict[str, object]]:
        """A describe as a run in its turn on the render line (``comfy_turn.in_turn``): the
        picture goes up, then through ``graph``, each node said on the job as it runs."""

        def run(client: StoppableClient, job: Job) -> dict[str, object]:
            job.phase("uploading")
            return self.describe(
                client,
                graph,
                data,
                filename,
                question,
                shape=shape,
                detail=detail,
                temperature=temperature,
                on_node=node_phase(graph, job),
            )

        return run


# Which pipeline answers: asked by describe, build, looks, prompts and the refine loop.


def text_workflows(comfy: ComfyService, studio: Studio) -> list[dict]:
    return [w for w in comfy.workflows(studio.folder) if w["type"] == "text"]


def chosen_pipeline(
    comfy: ComfyService, settings: SettingsService, studio: Studio, override: str | None
) -> dict | None:
    """The describe pipeline: the one asked for, else the saved one, else the first found."""
    found = text_workflows(comfy, studio)
    wanted = override or settings.get().get("describe_workflow")
    if wanted:
        return next((w for w in found if w["ref"] == wanted or w["name"] == wanted), None)
    return found[0] if found else None


def describe_pipeline(
    comfy: ComfyService, settings: SettingsService, studio: Studio, override: str | None
) -> tuple[dict, dict]:
    """The describe pipeline to run and its graph, or a ValueError saying why there is none."""
    chosen = chosen_pipeline(comfy, settings, studio, override)
    if chosen is None:
        wanted = override or settings.get().get("describe_workflow")
        if wanted:
            raise Invalid(
                "describe.pipeline_gone",
                "no describe pipeline named {name} is set up any more; choose another",
                name=wanted,
            )
        raise Invalid(
            "describe.no_pipeline",
            "no describe pipeline is set up; import a workflow with a Generate Text node"
            " from the pipeline step, or use the bundled starter",
        )
    graph = load_workflow(chosen["path"])
    problem = describe_workflow_ok(graph)
    if problem:
        raise Invalid(
            "describe.pipeline_unfit",
            "{name} cannot describe a picture: {problem}",
            name=chosen["name"],
            problem=problem,
        )
    return chosen, graph
