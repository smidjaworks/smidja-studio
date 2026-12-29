"""Which files in the game's folder came from which models, and what their licences let you do.

The files are the sheets, the sounds and the lines the game export put there: the export's plan,
with the options it was last run with, says which it writes and what each one's files are called;
one counts as in the folder when the folder's ledger records one of its files and the file is there,
whether an export would write the sounds now or not. Each sheet
is made from a frame set, and the set's history (``lineage``) goes up to the renders it came from:
every render or kept still there names the pipeline it was made with. Each pipeline's models and
their licences are ``model_licences``': read off the pipeline as it is now, since a render keeps
only the pipeline's name, and found in the project the render is in (the set's, when its node
names none), whichever game the page has open. A set with no render in its history (footage, or
drawn by hand) was made by no model.

A sound is made from its tracks. One the voice server made came from the server's model for speech or
for effects (``SPEECH``, ``EFFECTS``: a take does not say which model it was, so another engine in
the server has to be said here); any other from the pipeline its own history, or its entry in the
assets, names. A sound file handed in was made by no model, as footage is.

A file's verdict is its worst pipeline's, ``none`` for one no model made. ``counts`` say how many
files need a look (a model not licensed for a game you sell there, or one the list does not know),
carry a condition (a credit, a revenue cap), are clear, or were made by no model; ``credits`` and
``models`` are what the credits and the store's AI disclosure name."""

from __future__ import annotations

from collections.abc import Callable, Collection
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Invalid, Missing

from .... import lineage, model_licences
from ....catalog.rows import Snapshot
from ....model_licences import ModelUse, Verdict
from ....services.comfy_service import ComfyService, read_graph
from ....services.registry import Registry
from ....set_rows import SetRows
from ..catalog_links import known_project
from ..catalog_service import SoundsRead
from . import game_root
from .game import ExportRow, ExportSent, plan, slot_id
from .sounds import COPIED, SoundExportRow
from .sounds_found import source_of
from .told import ToldRow

# A history node as the lineage answers it: kind, workflow, media and the rest of its summary.
Node = dict[str, object]
AtlasOf = Callable[[str], dict[str, object] | None]
EntryOf = Callable[[str], dict[str, object] | None]

FileVerdict = Literal["ok", "condition", "unknown", "not_commercial", "not_here", "none"]
LOOK: tuple[FileVerdict, ...] = ("unknown", "not_commercial", "not_here")
# How far up a set's history is read: a sheet, its set, a clip, the still it started from...
DEPTH = 12
# The voice server as a pipeline is named, and the models it runs, as the list knows them.
SERVER = "smidja-voice"
SPEECH, EFFECTS = "Qwen3-TTS", "MOSS-SoundEffect"


class PipelineUse(TypedDict):
    ref: str
    name: str
    verdict: Verdict
    models: list[ModelUse]
    gone: NotRequired[bool]


class LicenceFile(TypedDict):
    """A file in the game's folder. ``set`` is a sheet's frame set, empty for a sound or a line,
    whose ``tracks`` are the assets it plays."""

    path: str
    id: str
    kind: Literal["sheet", "sound", "line"]
    set: str
    tracks: list[str]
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


def _in_folder(root: Path, row: ToldRow) -> str | None:
    """The sheet's or the sound's file the ledger records and the folder holds, its picture or its
    first take before its atlas or the engine's file; None when there is none."""
    held = [
        p["path"] for p in row.get("paths") or [] if p["recorded"] and (root / p["path"]).is_file()
    ]
    return min(held, key=lambda path: (not path.endswith((".png", *COPIED)), path), default=None)


def _source(snapshot: Snapshot, row: ExportRow) -> tuple[str, str] | None:
    """The project folder and name of the frame set the sheet is packed from."""
    animation_id = slot_id(row)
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


def _track_history(folder: Path, entry: dict[str, object]) -> list[Node]:
    """Every item the track ``entry`` was made from, in the history of the game at ``folder``, and
    the track itself, which names its pipeline when it was rendered. One no history names is read
    from its entry."""
    item = lineage.ref("library", None, str(entry["id"]))
    nodes = [*lineage.default(folder).walk(item, "up", DEPTH)["nodes"].values()]
    params = entry.get("params")
    workflow = cast("Node", params).get("workflow") if isinstance(params, dict) else None
    if workflow and not any(node.get("workflow") for node in nodes):
        made_in = entry.get("project_path")
        nodes.append({"kind": "render", "project": made_in, "workflow": workflow, "media": "audio"})
    return nodes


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

    def sheet(
        self, path: str, row: ExportRow, made_from: list[Node], set_name: str, folder: Path
    ) -> LicenceFile:
        used = [self.pipeline(key) for key in _pipelines_of(made_from, folder)]
        return {
            "path": path,
            "id": row["id"],
            "kind": "sheet",
            "set": set_name,
            "tracks": [],
            "verdict": _verdict(used),
            "pipelines": used,
            "renders": _renders(made_from),
            "media": sorted({str(n["media"]) for n in made_from if n.get("media")}),
        }

    def _served(self, does: str, model: str) -> PipelineUse:
        """The voice server as what made a track: ``does`` is voices or effects."""
        use = model_licences.use_of(model, self.region)
        ref = f"{SERVER}:{does}"
        return {"ref": ref, "name": SERVER, "verdict": use["verdict"], "models": [use]}

    def sound(
        self, path: str, row: SoundExportRow, heard: SoundsRead, entry_of: EntryOf, folder: Path
    ) -> LicenceFile:
        """A sound or a line, by what each of its tracks was made with."""
        used: dict[str, PipelineUse] = {}
        made_from: list[Node] = []
        effects = {take["library_id"] for take in heard.takes}
        tracks = [take["track"] for take in row["takes"]]
        for track in tracks:
            if track in heard.spoken:
                used[SPEECH] = self._served("voices", SPEECH)
            elif track in effects:
                used[EFFECTS] = self._served("effects", EFFECTS)
            elif entry := entry_of(track):
                nodes = _track_history(folder, entry)
                made_from += [node for node in nodes if node not in made_from]
                for key in _pipelines_of(nodes, folder):
                    used["|".join(key)] = self.pipeline(key)
        pipelines = [*used.values()]
        return {
            "path": path,
            "id": row["id"],
            "kind": "line" if "words" in row else "sound",
            "set": "",
            "tracks": tracks,
            "verdict": _verdict(pipelines),
            "pipelines": pipelines,
            "renders": _renders(made_from),
            "media": ["audio"],
        }


def _verdict(used: Collection[PipelineUse]) -> FileVerdict:
    return model_licences.worst([u["verdict"] for u in used]) if used else "none"


def _renders(made_from: list[Node]) -> int:
    return sum(1 for n in made_from if n.get("kind") == "render")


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
    heard: SoundsRead,
    entry_of: EntryOf,
    work: Path,
    atlas_of: AtlasOf | None = None,
) -> LicenceCheck:
    """The files the game export put in the game's folder, each with the models it came from.
    ``heard`` are the game's sounds and lines, ``entry_of`` finds a track in the assets, and
    ``work`` is the open game's work folder, whose history says how a track was made."""
    root = game_root(body.get("folder"))
    source = source_of(heard, entry_of)
    everything: ExportSent = {**body, "which": "all"}
    planned = plan(snapshot, registry, everything, atlas_of=atlas_of, sounds=source)
    run = Check(comfy, region)
    files = _sheets(run, snapshot, registry, planned["rows"], root)
    sounds = planned["sounds"]
    for row in sounds["rows"] if sounds else []:
        if row["exportable"] and (path := _in_folder(root, row)):
            files.append(run.sound(path, row, heard, entry_of, work))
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


def _sheets(
    run: Check, snapshot: Snapshot, registry: Registry, rows: list[ExportRow], root: Path
) -> list[LicenceFile]:
    files: list[LicenceFile] = []
    for row in rows:
        path = _in_folder(root, row) if row["exportable"] else None
        source = _source(snapshot, row) if path else None
        if path is None or source is None:
            continue
        # A set of a project the workbench no longer knows has no history to read.
        folder = _set_folder(registry, source[0])
        made_from = _history(folder, source[1]) if folder is not None else []
        files.append(run.sheet(path, row, made_from, source[1], folder if folder else root))
    return files


def _rank(verdict: FileVerdict) -> int:
    """Worst first: a file to look at before one that is clear, and one no model made last."""
    return -1 if verdict == "none" else model_licences.ORDER.index(verdict)
