"""Which files in the game's folder came from which models, and what their licences let you do.

The files are the sheets the game export put there: the export's plan, with the options it was
last run with, says which sheets it writes and what each one's files are called; a sheet counts as
in the folder when the folder's ledger records one of its files and the file is there. Each sheet
is made from a frame set, and the set's history (``lineage``) goes up to the renders it came from:
every render or kept still there names the pipeline it was made with. Each pipeline's models and
their licences are ``model_licences``': read off the pipeline as it is now, since a render keeps
only the pipeline's name, and found in the project the render is in (the set's, when its node
names none), whichever game the page has open. A set with no render in its history (footage, or
drawn by hand) was made by no model.

A file's verdict is its worst pipeline's, ``none`` for one no model made. ``counts`` say how many
files need a look (a model not licensed for a game you sell there, or one the list does not know),
carry a condition (a credit, a revenue cap), are clear, or were made by no model; ``credits`` and
``models`` are what the credits and the store's AI disclosure name."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from sprite_workbench.web.errors import Invalid, Missing

from .... import lineage, model_licences
from ....catalog.rows import Snapshot
from ....model_licences import ModelUse, Verdict
from ....services.comfy_service import ComfyService, read_graph
from ....services.registry import Registry
from ....set_rows import SetRows
from ..catalog_links import known_project
from . import game_root
from .game import ExportRow, ExportSent, plan

# A history node as the lineage answers it: kind, workflow, media and the rest of its summary.
Node = dict[str, object]
AtlasOf = Callable[[str], dict[str, object] | None]

FileVerdict = Literal["ok", "condition", "unknown", "not_commercial", "not_here", "none"]
LOOK: tuple[FileVerdict, ...] = ("unknown", "not_commercial", "not_here")
# How far up a set's history is read: a sheet, its set, a clip, the still it started from...
DEPTH = 12


class PipelineUse(TypedDict):
    ref: str
    name: str
    verdict: Verdict
    models: list[ModelUse]
    gone: NotRequired[bool]


class LicenceFile(TypedDict):
    path: str
    id: str
    set: str
    verdict: FileVerdict
    pipelines: list[PipelineUse]
    renders: int
    media: list[str]


class LicenceCounts(TypedDict):
    look: int
    condition: int
    ok: int
    none: int


class GameModel(TypedDict):
    """One model the files came from (or a file the list does not know), with its pipelines."""

    name: str
    verdict: Verdict
    licence: str | None
    pipelines: list[str]
    files: int
    page: NotRequired[str]
    url: NotRequired[str]
    terms: NotRequired[str]
    credit: NotRequired[str]


class LicenceCheck(TypedDict):
    region: str
    read: str
    files: list[LicenceFile]
    counts: LicenceCounts
    credits: list[str]
    models: list[str]
    media: list[str]
    uses: list[GameModel]


def _in_folder(root: Path, row: ExportRow) -> str | None:
    """The sheet's file the ledger records and the folder holds, its picture before its atlas
    or the engine's file; None when there is none."""
    held = [
        p["path"] for p in row.get("paths") or [] if p["recorded"] and (root / p["path"]).is_file()
    ]
    return min(held, key=lambda path: (not path.endswith(".png"), path), default=None)


def _source(snapshot: Snapshot, row: ExportRow) -> tuple[str, str] | None:
    """The project folder and name of the frame set the sheet is packed from."""
    animation_id = row["animation_id"].split(":", 1)[0]
    animation = next((a for a in snapshot["animations"] if a["id"] == animation_id), None)
    source = animation.get("source") if animation else None
    if not source or source.get("kind") != "frameset":
        return None
    return source.get("project") or "", source["ref"]


def _set_folder(registry: Registry, project: str) -> Path | None:
    """The folder of the known project a set is in; None for one the workbench does not know."""
    try:
        return Path(known_project(registry, project)["path"])
    except Missing:
        return None


def _history(folder: Path, name: str) -> list[Node]:
    """Every item the set was made from, its own node left out. The set's item is keyed by its
    row's id; one recorded under its name (before ids, or with no row) is read when that has none."""
    store = lineage.default(folder)
    for key in dict.fromkeys((SetRows(folder).key(name), name)):
        item = lineage.ref("frameset", folder, key)
        own = lineage.key_of(item)
        walked = store.walk(item, "up", DEPTH)
        if own in walked["nodes"]:
            return [node for at, node in walked["nodes"].items() if at != own]
    return []


# A pipeline as a render names it: the project folder it was made in, and its ref.
PipelineKey = tuple[str, str]


def _render_folder(game: object, folders: dict[str, Path]) -> str | None:
    """The folder of the game a history node names (``game``, its id), or the id itself when no
    known game has it; None for a node that names no game."""
    if not isinstance(game, str) or not game:
        return None
    found = lineage.folder_of(game, folders)
    return str(found) if found is not None else game


def _pipelines_of(made_from: list[Node], folder: Path) -> list[PipelineKey]:
    """The pipelines ``made_from`` names, once each, each with the project its render is in (the
    set's ``folder`` when the node names none): a ``project:`` pipeline is that project's. A
    render of a game no longer known keeps its game's id, a folder no pipeline is found in."""
    folders = lineage.game_folders()
    keys = {
        (_render_folder(n.get("project"), folders) or str(folder), str(n["workflow"]))
        for n in made_from
        if n.get("workflow")
    }
    return sorted(keys, key=lambda key: (key[1], key[0]))


class Check:
    """One check: the pipelines read once each (a project's own by its folder), for a studio in
    ``region``."""

    def __init__(self, comfy: ComfyService, region: str) -> None:
        self.comfy = comfy
        self.region = region
        self.pipelines: dict[PipelineKey, PipelineUse] = {}

    def pipeline(self, key: PipelineKey) -> PipelineUse:
        if key not in self.pipelines:
            self.pipelines[key] = self._read(*key)
        return self.pipelines[key]

    def _read(self, folder: str, ref: str) -> PipelineUse:
        name = ref.partition(":")[2] or ref
        name = name.removesuffix(".json")
        try:
            path = self.comfy.resolve_workflow(ref, Path(folder))
        except Invalid:
            return {"ref": ref, "name": name, "verdict": "unknown", "models": [], "gone": True}
        found = model_licences.of_graph(read_graph(path), self.region)
        return {"ref": ref, "name": name, **found}

    def file(
        self, path: str, row: ExportRow, made_from: list[Node], set_name: str, folder: Path
    ) -> LicenceFile:
        used = [self.pipeline(key) for key in _pipelines_of(made_from, folder)]
        verdict: FileVerdict = (
            model_licences.worst([u["verdict"] for u in used]) if used else "none"
        )
        return {
            "path": path,
            "id": row["id"],
            "set": set_name,
            "verdict": verdict,
            "pipelines": used,
            "renders": sum(1 for n in made_from if n.get("kind") == "render"),
            "media": sorted({str(n["media"]) for n in made_from if n.get("media")}),
        }


def _counts(files: list[LicenceFile]) -> LicenceCounts:
    return {
        "look": sum(1 for f in files if f["verdict"] in LOOK),
        "condition": sum(1 for f in files if f["verdict"] == "condition"),
        "ok": sum(1 for f in files if f["verdict"] == "ok"),
        "none": sum(1 for f in files if f["verdict"] == "none"),
    }


def _named(files: list[LicenceFile]) -> tuple[list[str], list[str]]:
    """The credits the models ask for, and the models' names, once each."""
    uses = [m for f in files for p in f["pipelines"] for m in p["models"]]
    credits = sorted({m["credit"] for m in uses if "credit" in m})
    models = sorted({m["model"] for m in uses if m["model"]})
    return credits, models


def _model_of(use: ModelUse) -> GameModel:
    row: GameModel = {
        "name": use["model"] or use["file"],
        "verdict": use["verdict"],
        "licence": use["licence"],
        "pipelines": [],
        "files": 0,
    }
    if "page" in use:
        row["page"] = use["page"]
    model_licences.add_terms(row, use)
    return row


def _uses(files: list[LicenceFile]) -> list[GameModel]:
    """The models the files came from, a row each: the pipelines that ran it, the files it is
    in; worst first, then by name."""
    rows: dict[str, GameModel] = {}
    for f in files:
        seen: set[str] = set()
        for pipeline in f["pipelines"]:
            for use in pipeline["models"]:
                row = rows.setdefault(use["model"] or use["file"], _model_of(use))
                if pipeline["name"] not in row["pipelines"]:
                    row["pipelines"].append(pipeline["name"])
                if row["name"] not in seen:
                    seen.add(row["name"])
                    row["files"] += 1
    ranked = sorted(rows.values(), key=lambda r: r["name"].lower())
    return sorted(ranked, key=lambda r: -model_licences.ORDER.index(r["verdict"]))


def check(
    snapshot: Snapshot,
    registry: Registry,
    comfy: ComfyService,
    body: ExportSent,
    region: str,
    *,
    atlas_of: AtlasOf | None = None,
) -> LicenceCheck:
    """The files the game export put in the game's folder, each with the models it came from."""
    root = game_root(body.get("folder"))
    planned = plan(snapshot, registry, {**body, "which": "all"}, atlas_of=atlas_of)
    run = Check(comfy, region)
    files: list[LicenceFile] = []
    for row in planned["rows"]:
        path = _in_folder(root, row) if row["exportable"] else None
        source = _source(snapshot, row) if path else None
        if path is None or source is None:
            continue
        # A set of a project the workbench no longer knows has no history to read.
        folder = _set_folder(registry, source[0])
        made_from = _history(folder, source[1]) if folder is not None else []
        files.append(run.file(path, row, made_from, source[1], folder if folder else root))
    files.sort(key=lambda f: (-_rank(f["verdict"]), f["path"]))
    credits, models = _named(files)
    return {
        "region": region,
        "read": model_licences.table()["read"],
        "files": files,
        "counts": _counts(files),
        "credits": credits,
        "models": models,
        "media": sorted({m for f in files if f["verdict"] != "none" for m in f["media"]}),
        "uses": _uses(files),
    }


def _rank(verdict: FileVerdict) -> int:
    """Worst first: a file to look at before one that is clear, and one no model made last."""
    return -1 if verdict == "none" else model_licences.ORDER.index(verdict)
