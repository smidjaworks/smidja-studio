"""What a pipeline's models let you do with what it makes: the models the app knows, by licence.

The list is data, ``model_licences.json`` beside this module: each licence's name, its verdict
for a game you sell (``ok``, ``condition`` or ``not_commercial``), the countries it leaves out
(``outside``), a credit it asks for, its terms in a line and where to read it; each model's name,
the words its files are known by (``match``) and its licence, with the date they were read. The
page
(``page``), what it is used for (``used_for``), and whether it is *supported*: ``starter`` when
a starter pipeline the app ships runs it (``starters`` names the files), ``works`` for any other
model a pipeline may load. A model may name a licence text of its own (``licence_url``). The
models drift, so the list is a summary to help choose, never a ruling.

A pipeline names its models as files (``qwen_image_2.1_int8.safetensors``): every literal input
of its graph that ends like a model file. Each file is matched against the list in its order, the
first model whose word is in the file's name (case, spaces, dots, hyphens and underscores aside)
winning, so a more particular model comes before a broader one (``qwen_image_2.1`` before
``qwen_image``). A file no model matches is *not known*. A pipeline's verdict is its worst
model's, for a studio in ``region`` (``eu``, or ``elsewhere``): a model whose licence leaves the
region out is ``not_here`` there."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

Verdict = Literal["ok", "condition", "unknown", "not_commercial", "not_here"]
# Worst last: a pipeline says the worst of its models'.
ORDER: tuple[Verdict, ...] = ("ok", "condition", "unknown", "not_commercial", "not_here")
# Where a studio may be, the first when settings say nothing; settings_registry.STUDIO_REGIONS
# names each for the page.
REGIONS = ("eu", "elsewhere")
# What ends a model file's name in a ComfyUI graph.
MODEL_SUFFIXES = (".safetensors", ".gguf", ".ckpt", ".pt", ".pth", ".bin", ".onnx", ".sft")


class Licence(TypedDict):
    name: str
    verdict: Verdict
    url: NotRequired[str]
    terms: NotRequired[str]
    credit: NotRequired[str]
    outside: NotRequired[list[str]]
    from_press: NotRequired[bool]


Support = Literal["starter", "works"]


class KnownModel(TypedDict):
    name: str
    match: list[str]
    licence: str
    used_for: str
    page: str
    support: Support
    starters: NotRequired[list[str]]
    licence_url: NotRequired[str]


class Table(TypedDict):
    read: str
    licences: dict[str, Licence]
    models: list[KnownModel]


class ModelUse(TypedDict):
    """One model file a pipeline names, as the list knows it (``model`` None: not known)."""

    file: str
    model: str | None
    licence: str | None
    verdict: Verdict
    terms: NotRequired[str]
    credit: NotRequired[str]
    url: NotRequired[str]
    page: NotRequired[str]


class ModelRow(TypedDict):
    """One model of the list as the models page shows it, read for a studio in a region."""

    name: str
    used_for: str
    page: str
    support: Support
    starters: list[str]
    licence: str
    verdict: Verdict
    terms: NotRequired[str]
    credit: NotRequired[str]
    url: NotRequired[str]
    from_press: NotRequired[bool]


class PipelineLicence(TypedDict):
    verdict: Verdict
    models: list[ModelUse]


@cache
def table() -> Table:
    """The list, read once."""
    text = Path(__file__).with_name("model_licences.json").read_text(encoding="utf-8")
    return cast(Table, json.loads(text))


def _plain(text: str) -> str:
    return re.sub(r"[\s._-]+", "", text.lower())


def model_files(graph: dict[str, object]) -> list[str]:
    """Every model file a graph names, once each, in the order its nodes have them."""
    found: list[str] = []
    for node in graph.values():
        inputs = node.get("inputs") if isinstance(node, dict) else None
        for value in (inputs or {}).values() if isinstance(inputs, dict) else ():
            if isinstance(value, str) and value.lower().endswith(MODEL_SUFFIXES):
                name = value.replace("\\", "/").rsplit("/", 1)[-1]
                if name not in found:
                    found.append(name)
    return found


def known(file: str) -> KnownModel | None:
    """The first model of the list whose word is in ``file``'s name, or None."""
    plain = _plain(file)
    return next(
        (m for m in table()["models"] if any(_plain(word) in plain for word in m["match"])),
        None,
    )


def verdict_of(licence: Licence, region: str) -> Verdict:
    """What the licence lets a studio in ``region`` do with what the model makes."""
    if region in licence.get("outside", []):
        return "not_here"
    return licence["verdict"]


class Terms(TypedDict, total=False):
    """What a licence says besides its verdict, each key only when it says it: its terms in a
    line, the credit it asks for and where to read it. A licence, a use and a row all carry it."""

    terms: str
    credit: str
    url: str


def add_terms(to: Terms, said: Terms, url: str | None = None) -> None:
    """``said``'s terms, credit and link put on ``to``; ``url`` (a model's own licence text) in
    place of ``said``'s link."""
    if "terms" in said:
        to["terms"] = said["terms"]
    if "credit" in said:
        to["credit"] = said["credit"]
    link = url or said.get("url")
    if link:
        to["url"] = link


def studio_region(settings: Mapping[str, object]) -> str:
    """Where settings say the studio is: one of ``REGIONS``, the first when they say none."""
    region = settings.get("studio_region")
    return region if isinstance(region, str) and region in REGIONS else REGIONS[0]


def use_of(file: str, region: str) -> ModelUse:
    model = known(file)
    if model is None:
        return {"file": file, "model": None, "licence": None, "verdict": "unknown"}
    licence = table()["licences"][model["licence"]]
    use: ModelUse = {
        "file": file,
        "model": model["name"],
        "licence": licence["name"],
        "verdict": verdict_of(licence, region),
    }
    add_terms(use, licence, model.get("licence_url"))
    use["page"] = model["page"]
    return use


def row_of(model: KnownModel, region: str) -> ModelRow:
    licence = table()["licences"][model["licence"]]
    row: ModelRow = {
        "name": model["name"],
        "used_for": model["used_for"],
        "page": model["page"],
        "support": model["support"],
        "starters": model.get("starters", []),
        "licence": licence["name"],
        "verdict": verdict_of(licence, region),
    }
    add_terms(row, licence, model.get("licence_url"))
    if licence.get("from_press"):
        row["from_press"] = True
    return row


def rows(region: str) -> list[ModelRow]:
    """Every model of the list, the supported ones (a starter runs it) first, then by name."""
    every = [row_of(model, region) for model in table()["models"]]
    return sorted(every, key=lambda row: (row["support"] != "starter", row["name"].lower()))


def worst(verdicts: list[Verdict]) -> Verdict:
    return max(verdicts, key=ORDER.index) if verdicts else "unknown"


def of_graph(graph: dict[str, object], region: str) -> PipelineLicence:
    """The models a pipeline names, each with its licence, and the pipeline's verdict."""
    uses = [use_of(file, region) for file in model_files(graph)]
    return {"verdict": worst([u["verdict"] for u in uses]), "models": uses}
