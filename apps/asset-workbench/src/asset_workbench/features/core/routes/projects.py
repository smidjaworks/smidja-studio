"""The persisted projects list: read it, add to it, remove from it, open one."""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, field_validator

from sprite_workbench.web.errors import Missing
from workbench_fs import current

from .... import activity_days, godot_project, projects, sources
from ....projectdir import DIRNAME
from ....services import game_relocate, godot_move, updates
from ....services.registry import Registry
from ....services.thumbs_cache import ThumbCache
from ....web.deps import get_registry, get_thumb_cache
from ....web.imaging import thumb_response
from ....web.wire import IdBody
from ..summary import preview_files, summarize

router = APIRouter()


class FolderGodot(TypedDict):
    """A folder as the open dialog reads it: a Godot project or not, and if so its facts."""

    project: bool
    folder: str
    name: str | None
    version: str | None
    work: str | None
    worked: bool
    gitignore: list[str]


class AddBody(BaseModel):
    path: str
    label: str | None = None
    # Where the build half writes its output; the project's out/ when omitted.
    output_root: str | None = None
    # A Godot project: add smidja/'s renders, frames and out to its .gitignore (ADR 0006).
    gitignore: bool = False

    @field_validator("path")
    @classmethod
    def _path_must_be_there(cls, value: str) -> str:
        if not value:
            raise ValueError("path is required")
        return value


@router.get("/projects.json")
def list_projects(registry: Registry = Depends(get_registry)) -> dict:
    # No game is "the open one" (ADR 0009): a page knows its game from its own address.
    return {"entries": registry.entries()}


@router.get("/projects/closed.json")
def closed_projects(registry: Registry = Depends(get_registry)) -> dict:
    """Projects closed from their tab, newest first, for the tabs' open menu."""
    return {"entries": registry.closed()}


@router.get("/projects/summaries.json")
def summaries(registry: Registry = Depends(get_registry)) -> dict:
    """What each game holds, by id, for the landing page's cards: its own folder's counts and
    how many footage folders it reads."""
    return {
        entry["id"]: {
            **summarize(projects.work_root(entry), entry.get("output_root"), entry.get("frames")),
            "sources": len(sources.load(projects.work_root(entry))),
        }
        for entry in registry.entries()
    }


@router.get("/projects/activity.json")
def activity(days: int = 182, registry: Registry = Depends(get_registry)) -> dict:
    """What was done on each recent day across the saved projects, for the landing page's
    calendar. Quiet days are left out; each busy day says how much of what kind, and in
    which projects (by id)."""
    days = max(1, min(days, 366))
    by_path = {str(projects.work_root(entry)): entry["id"] for entry in registry.entries()}
    window = activity_days.window([Path(p) for p in by_path], days)
    return {
        "days": [
            {
                "date": day["date"],
                "total": day["total"],
                "kinds": day["kinds"],
                "projects": [by_path[p] for p in day["projects"] if p in by_path],
            }
            for day in window
        ]
    }


@router.get("/projects/{entry_id}/preview/{index}")
def preview(
    request: Request,
    entry_id: str,
    index: int,
    w: int = 160,
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
):
    entry = registry.entry(entry_id)
    files = preview_files(projects.work_root(entry)) if entry else []
    if not 0 <= index < len(files):
        raise Missing(
            "project.preview_missing",
            "project {id} has no preview {index}",
            id=entry_id,
            index=index,
        )
    return thumb_response(str(files[index]), f"{entry_id}:{index}", w, cache, request)


@router.post("/projects/add")
def add(body: AddBody, registry: Registry = Depends(get_registry)) -> dict:
    entry = registry.add(
        current().typed(body.path),
        label=body.label,
        output_root=current().typed(body.output_root) if body.output_root else None,
    )
    if body.gitignore and projects.is_godot(entry):
        godot_project.ignore_in_git(entry["path"])
    return entry


def _worked_in(folder: Path) -> bool:
    """Whether the workbench keeps a game's own state in ``folder``; a missing folder is not."""
    try:
        return (folder / DIRNAME).is_dir()
    except OSError:
        return False


@router.get("/projects/godot.json", response_model=None)
def godot_folder(path: str) -> FolderGodot:
    """A folder as the open dialog reads it before it is opened: whether the workbench worked
    there already (any folder), and whether it is a Godot project, with its name and Godot
    version, where the game's work would go and the .gitignore lines it lacks. Reads, never
    writes."""
    folder = godot_project.project_of(current().typed(path))
    if not path.strip() or not godot_project.holds_project(folder):
        return {
            "project": False,
            "folder": str(folder),
            "name": None,
            "version": None,
            "work": None,
            "worked": bool(path.strip()) and _worked_in(folder),
            "gitignore": [],
        }
    facts = godot_project.facts(folder)
    work = folder / godot_project.WORK_DIR
    return {
        "project": True,
        "folder": str(folder),
        "name": facts["name"],
        "version": facts["version"],
        "work": str(work),
        "worked": (work / DIRNAME).is_dir() or _worked_in(folder),
        "gitignore": godot_project.git_missing(folder),
    }


# The contract between the workbench and the Godot addon; raised when an answer or an address the
# addon relies on changes its meaning.
GODOT_CONTRACT = 1


class GodotLink(TypedDict):
    """The game that lives in a Godot project's folder, for the addon in that project."""

    game: str | None
    label: str | None
    app_version: str
    contract: int


@router.get("/projects/godot/link", response_model=None)
def godot_link(folder: str, registry: Registry = Depends(get_registry)) -> GodotLink:
    """The listed game that lives in the Godot project at ``folder`` (or whose ``smidja/`` it is),
    asked by the Godot addon; ``game`` null when none is listed. Reads, never lists or opens one."""
    game, label = (registry.listed_at(folder) if folder.strip() else None) or (None, None)
    return {
        "game": game,
        "label": label,
        "app_version": updates.current_version(),
        "contract": GODOT_CONTRACT,
    }


class MoveBody(BaseModel):
    id: str
    folder: str


@router.post("/projects/godot/move/plan", response_model=None)
def move_plan(body: MoveBody, registry: Registry = Depends(get_registry)) -> godot_move.MovePlan:
    """What moving a game made before into the Godot project in ``folder`` moves. Moves nothing."""
    return godot_move.plan(registry, body.id, body.folder)


@router.post("/projects/godot/move")
def move(body: MoveBody, registry: Registry = Depends(get_registry)) -> dict[str, object]:
    """Move a game's work into the project's smidja/ and list it as a Godot game; the page opens
    it again. Refused while a render or a job runs in it."""
    return godot_move.move(registry, body.id, body.folder)


class RelocateBody(BaseModel):
    id: str
    folder: str


@router.post("/projects/relocate")
def relocate(body: RelocateBody, registry: Registry = Depends(get_registry)) -> dict[str, object]:
    """A listed game found at another place (moved, another drive, made on another system): its
    entry points there and every path it keeps under its old folder follows. Refused when the
    folder holds another game or none; the page opens it again."""
    return dict(game_relocate.relocate_game(registry, body.id, body.folder))


class RenameBody(BaseModel):
    id: str
    label: str


@router.post("/projects/rename")
def rename(body: RenameBody, registry: Registry = Depends(get_registry)) -> dict:
    """Give a game another name, the one on its tab and in lists; its folder stays."""
    return registry.rename(body.id, body.label)


@router.post("/projects/remove")
def remove(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    registry.remove(body.id)
    return {"removed": body.id}


class ProjectClosed(TypedDict):
    """Whether a game was let go; ``running`` says what keeps it open."""

    id: str
    closed: bool
    running: str | None


@router.post("/projects/close", response_model=None)
def close_project(body: IdBody, registry: Registry = Depends(get_registry)) -> ProjectClosed:
    """Let a game go when its last window closed (ADR 0009); one with renders or recipes running
    stays open until they end, and ``running`` says what runs."""
    running = registry.close(body.id)
    return ProjectClosed(id=body.id, closed=running is None, running=running)


@router.post("/projects/open")
def open_project(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.open(body.id).state()
