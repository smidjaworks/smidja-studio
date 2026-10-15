"""Item history: what each render, library entry and frame set was made from.

A link is recorded the moment something is made out of something else: a clip
rendered with a still as its start frame, a still kept to the library, a frame
set built from renders or decoded from a clip, a sheet packed from a set. The
item that was made also carries the link itself (its ``origin``), so a copied
index entry still says where it came from; this file is what answers the other
way round, "what was made from this?", across every project.

One ``lineage.json`` in the workbench home holds the items that take part in a
link (``nodes``, by key) and the links (``edges``, child to parent). Each node
keeps a small snapshot -- a thumbnail and the prompt, seed and workflow -- so a
parent that is later deleted, or drops out of its project's newest renders,
still shows in the history of what was made from it.
"""

from __future__ import annotations

import hashlib
import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import write_atomic

# The kinds an item can be, by where it lives: a render is held by a project, a
# library entry by the home, a frame set by a project's frames/ folder.
KINDS = ("render", "library", "frameset")

# How wide a snapshot thumbnail is; the history shows them small.
SNAPSHOT_WIDTH = 160

# The fields of a node that describe the item, as the history shows it.
_SUMMARY = ("label", "prompt", "seed", "workflow", "media", "file", "thumb", "at")

# Every read and write of the file in this process goes through one lock: renders land
# on a worker thread while a keep or a build is recorded from a request.
_LOCK = threading.Lock()


# Where a server keeps its files when it was pointed somewhere other than the home
# (a test, the schema's probe): set by `keep_in`, read by everything that records a link.
_home: Path | None = None


def keep_in(home: Path | None) -> None:
    """Keep the history in ``home`` (beside the library a server was given), or, with
    None, in the workbench home."""
    global _home
    _home = Path(home) if home is not None else None


def default_path() -> Path:
    from . import settings

    return (_home or settings.home()) / "lineage.json"


def default() -> Lineage:
    """The history in the workbench home, as it is now (the home can change under tests)."""
    return Lineage(default_path())


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ref(kind: str, project: str | Path | None, item_id: str) -> dict:
    """How a link names an item: what it is, the project folder holding it, its id.

    The project is a folder path rather than a project id, since a project opened from
    the command line has no id; a library entry belongs to no project.
    """
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    folder = str(Path(project).resolve()) if project and kind != "library" else None
    return {"kind": kind, "project": folder, "id": str(item_id)}


def key_of(item: dict) -> str:
    return f"{item['kind']}|{item.get('project') or ''}|{item['id']}"


def node(item: dict, *, file: str | Path | None = None, **summary) -> dict:
    """An item about to take part in a link: its ref and what it looks like.

    ``summary`` is any of label, prompt, seed, workflow and media; ``file`` is the
    picture (or clip) the snapshot thumbnail is made from.
    """
    known = {k: v for k, v in summary.items() if k in _SUMMARY and v not in (None, "")}
    return {**item, **known, **({"file": str(file)} if file else {})}


class Lineage:
    """The links between items, read fresh and written atomically."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.thumbs = self.path.with_name("lineage-thumbs")

    # ---- reading ---------------------------------------------------------

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"nodes": {}, "edges": []}
        if not isinstance(data, dict):
            return {"nodes": {}, "edges": []}
        nodes = data.get("nodes") if isinstance(data.get("nodes"), dict) else {}
        edges = [e for e in data.get("edges") or [] if isinstance(e, dict) and e.get("child") and e.get("parent")]
        return {"nodes": nodes, "edges": edges}

    def graph(self) -> dict:
        """The whole file: ``{"nodes": {key: node}, "edges": [edge]}``."""
        with _LOCK:
            return self._load()

    # ---- writing ---------------------------------------------------------

    def snapshot(self, file: str | Path | None) -> str | None:
        """A small thumbnail of ``file`` kept beside the index, named by its content.

        None when there is no file or it cannot be read as a picture, a clip or a track:
        the history then shows the item without a picture.
        """
        if not file or not Path(file).is_file():
            return None
        from .thumbs import thumbnail_of_file

        try:
            body = thumbnail_of_file(Path(file), SNAPSHOT_WIDTH)
        except Exception:  # noqa: BLE001 -- an unreadable file just has no snapshot
            return None
        name = hashlib.sha256(body).hexdigest()[:20] + ".jpg"
        target = self.thumbs / name
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            write_atomic_bytes(target, body)
        return name

    def record(self, child: dict, parents: list[dict], *, op: str, detail: str | None = None) -> dict:
        """Link ``child`` to each of ``parents`` and return the origin it should carry.

        ``child`` and each parent are :func:`node` dicts; a parent also has ``role``
        (how it was used: "start frame", "kept from", "frames of") and may have
        ``count`` (how many of the child's frames came from it). Thumbnails are made
        before the lock is taken, since decoding a clip's first frame is slow.
        """
        at = now()
        for item in (child, *parents):
            if "thumb" not in item:
                item["thumb"] = self.snapshot(item.get("file"))
        inputs = [
            {
                "ref": _ref_part(parent),
                "role": parent.get("role", ""),
                **({"count": parent["count"]} if parent.get("count") else {}),
                "snapshot": _summary(parent),
            }
            for parent in parents
        ]
        origin = {"op": op, "at": at, **({"detail": detail} if detail else {}), "inputs": inputs}
        child_key = key_of(child)
        with _LOCK:
            data = self._load()
            for item in (child, *parents):
                key = key_of(item)
                # A newer description wins, but a field the new one lacks keeps its old value.
                data["nodes"][key] = {**data["nodes"].get(key, {}), **_ref_part(item), **_summary(item)}
                data["nodes"][key].setdefault("at", at)
            data["nodes"][child_key]["origin"] = {**origin, "inputs": [
                {k: v for k, v in i.items() if k != "snapshot"} for i in inputs]}
            for parent in parents:
                parent_key = key_of(parent)
                # The same link made again (a set added to) replaces the old one.
                data["edges"] = [e for e in data["edges"] if not (
                    e["child"] == child_key and e["parent"] == parent_key and e.get("role") == parent.get("role"))]
                data["edges"].append({
                    "child": child_key, "parent": parent_key, "role": parent.get("role", ""), "op": op, "at": at,
                    **({"count": parent["count"]} if parent.get("count") else {}),
                    **({"detail": detail} if detail else {}),
                })
            write_atomic(self.path, json.dumps(data, indent=1))
        return origin

    # ---- walking ---------------------------------------------------------

    @staticmethod
    def parents(data: dict, key: str) -> list[dict]:
        return [e for e in data["edges"] if e["child"] == key]

    @staticmethod
    def children(data: dict, key: str) -> list[dict]:
        return [e for e in data["edges"] if e["parent"] == key]


def _ref_part(item: dict) -> dict:
    return {"kind": item["kind"], "project": item.get("project"), "id": item["id"]}


def _summary(item: dict) -> dict:
    return {k: item[k] for k in _SUMMARY if item.get(k) not in (None, "")}


def write_atomic_bytes(path: Path, body: bytes) -> None:
    """Write through a temporary name, so a crash never leaves half a thumbnail."""
    # A name of its own: two renders of the same picture may snapshot it at once.
    partial = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.part")
    partial.write_bytes(body)
    partial.replace(path)
