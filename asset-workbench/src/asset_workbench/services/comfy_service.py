"""Builds a comfy-batch client from the settings, lists and imports workflows.

A factory rather than a held client, so a changed ComfyUI host takes effect on
the next render. Tests pass their own factory to keep off the network. A
workflow's pipeline type (image / video / music) is read off the graph's node
class_types, so the page can tell presets apart at a glance.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path

from .. import settings
from .settings_service import SettingsService

# Workflows are exported as .json; only files count as templates.
_WORKFLOW_SUFFIX = ".json"

# Output-node signatures that give a workflow away as video or music; anything
# else is taken as image, the common case.
_VIDEO_MARKERS = ("videocombine", "savevideo", "createvideo")


def _default_factory(settings: dict):
    from comfy_batch import ComfyClient

    return ComfyClient(settings["comfy_host"])


def _class_types(path: Path) -> set[str]:
    """The set of node class_types in a workflow, or empty if unreadable."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    if not isinstance(data, dict):
        return set()
    types = set()
    for node in data.values():
        if isinstance(node, dict) and isinstance(node.get("class_type"), str):
            types.add(node["class_type"])
    return types


def pipeline_type(path: Path) -> str:
    """image / video / music, inferred from the workflow's output nodes.

    Tolerant: a file that will not parse is called ``image`` rather than an
    error, since this only decides which icon a preset wears.
    """
    types = {ct.lower() for ct in _class_types(path)}
    if any(any(m in t for m in _VIDEO_MARKERS) for t in types):
        return "video"
    if any("saveaudio" in t or ("audio" in t and "save" in t) for t in types):
        return "music"
    return "image"


def _dedupe(path: Path) -> Path:
    """`path`, or the first `<stem>-N.json` beside it that is free."""
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    index = 2
    while True:
        candidate = path.with_name(f"{stem}-{index}{suffix}")
        if not candidate.exists():
            return candidate
        index += 1


class ComfyService:
    """Hands out a ComfyUI client, and lists, resolves and imports presets."""

    def __init__(
        self,
        settings: SettingsService,
        factory: Callable[[dict], object] | None = None,
    ) -> None:
        self._settings = settings
        self._factory = factory or _default_factory

    def client(self):
        return self._factory(self._settings.get())

    def workflows(self) -> list[dict]:
        """The presets in the configured folder: name, path and pipeline type."""
        directory = self._settings.workflow_dir()
        if directory is None or not directory.is_dir():
            return []
        found = sorted(directory.glob(f"*{_WORKFLOW_SUFFIX}"), key=lambda p: p.name.lower())
        return [
            {"name": path.name, "path": str(path), "type": pipeline_type(path)}
            for path in found
        ]

    def resolve_workflow(self, name: str) -> Path:
        """The path of a named preset in the folder, refusing anything else."""
        directory = self._settings.workflow_dir()
        if directory is None:
            raise ValueError("no workflow folder set; choose one in settings")
        # Only a plain filename inside the folder, never a path that climbs out.
        candidate = (directory / name).resolve()
        if candidate.parent != directory.resolve() or not candidate.is_file():
            raise ValueError(f"no such workflow: {name}")
        return candidate

    def import_workflow(self, src: Path) -> dict:
        """Copy a ComfyUI API-format preset into the workflow folder.

        With no folder set yet, a managed one is created under the workbench
        home and remembered, so the first import just works. A UI-format export
        is refused with the message that names the right ComfyUI menu item.
        """
        from comfy_batch.workflow import load_workflow

        src = Path(src)
        if not src.is_file():
            raise FileNotFoundError(f"no such file: {src}")
        if src.suffix.lower() != _WORKFLOW_SUFFIX:
            raise ValueError("a preset is a ComfyUI workflow .json file")
        load_workflow(src)  # validates the API format, raising ValueError otherwise

        directory = self._settings.workflow_dir()
        if directory is None:
            directory = settings.home() / "workflows"
            directory.mkdir(parents=True, exist_ok=True)
            self._settings.update({"workflow_dir": str(directory)})
        else:
            directory.mkdir(parents=True, exist_ok=True)

        dest = _dedupe(directory / src.name)
        shutil.copyfile(src, dest)
        return {"name": dest.name, "path": str(dest), "type": pipeline_type(dest)}
