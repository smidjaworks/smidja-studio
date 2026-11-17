"""A frame set's versions: every save that changes its frames, kept as history.

A set's first version is its own folder, the frames it was made with. Every pick, every edit
save and every going back makes the next version: a folder of its own under
``<output_root>/versions/<set>/<n>/``, never written again once made, so any version can be
looked at, made the current again, or turned into a set of its own. ``versions.json`` beside
them says which is the current one (what pick, pack, compose and the catalog read) and which
one edit works on (``edit_base``): edit keeps its hand work beside its cutouts and lays it on
the frames it started from, so its saves are versions of their own without the work being
laid on twice.

A set from before versions is read into them once (``adopt``): its frames, then its picks,
then its cutouts while they were saved from the frames edit read.
"""

from __future__ import annotations

import json
import os
import shutil
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .atomic import write_json
from .outputs import images_in

FILE = "versions.json"
PICK_SCRATCH = ".pick"
By = Literal["import", "pick", "edit", "revert"]

_LOCK = threading.RLock()


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Version:
    n: int
    what: str
    detail: str | None
    at: str | None
    count: int
    by: By
    base: int | None

    def as_dict(self) -> dict:
        return {
            "n": self.n,
            "what": self.what,
            "detail": self.detail,
            "at": self.at,
            "count": self.count,
            "by": self.by,
            "base": self.base,
        }


class Versions:
    """The versions of the set whose first frames are ``folder``, kept under ``root``."""

    def __init__(self, folder: str | Path, output_root: str | Path) -> None:
        self.folder = Path(folder)
        self.name = self.folder.resolve().name
        self.root = Path(output_root) / "versions" / self.name

    # ---- reading ---------------------------------------------------------------

    def _read(self) -> dict | None:
        try:
            data = json.loads((self.root / FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or not isinstance(data.get("versions"), list):
            return None
        return data

    def _data(self) -> dict:
        data = self._read()
        if data is None:
            return self._first()
        # A version whose folder was cleared away (a prune) is gone from the list too.
        data["versions"] = [
            v for v in data["versions"] if int(v["n"]) == 1 or (self.root / str(v["n"])).is_dir()
        ]
        return data

    def _first(self) -> dict:
        count = len(images_in(self.folder))
        return {
            "current": 1,
            "edit_base": 1,
            "versions": [
                {
                    "n": 1,
                    "what": f"{count} frames",
                    "detail": None,
                    "at": None,
                    "count": count,
                    "by": "import",
                    "base": None,
                }
            ],
        }

    def exists(self) -> bool:
        return self._read() is not None

    def all(self) -> list[Version]:
        """Every version, newest first."""
        found = [_version(v) for v in self._data()["versions"]]
        return sorted(found, key=lambda v: v.n, reverse=True)

    def get(self, n: int) -> Version:
        for v in self.all():
            if v.n == n:
                return v
        raise KeyError(n)

    @property
    def current(self) -> int:
        return int(self._data()["current"])

    @property
    def edit_base(self) -> int:
        return int(self._data().get("edit_base") or self.current)

    def folder_of(self, n: int) -> Path:
        """Where version ``n``'s frames are."""
        return self.folder if n == 1 else self.root / str(n)

    def current_folder(self) -> Path:
        return self.folder_of(self.current)

    def edit_folder(self) -> Path:
        return self.folder_of(self.edit_base)

    def pick_scratch(self) -> Path:
        """Where the pick page's save is written before it becomes a version."""
        return self.root / PICK_SCRATCH

    def as_dict(self) -> dict:
        data = self._data()
        return {
            "current": int(data["current"]),
            "edit_base": int(data.get("edit_base") or data["current"]),
            "versions": [v.as_dict() for v in self.all()],
        }

    # ---- writing ---------------------------------------------------------------

    def _write(self, data: dict) -> None:
        write_json(self.root / FILE, data)

    def _next(self, data: dict) -> int:
        return max(int(v["n"]) for v in data["versions"]) + 1

    def _add(
        self,
        data: dict,
        source: Path,
        *,
        what: str,
        detail: str | None,
        by: By,
        base: int | None,
        move: bool = False,
        link: bool = False,
    ) -> Version:
        n = self._next(data)
        target = self.root / str(n)
        shutil.rmtree(target, ignore_errors=True)
        _snapshot(source, target, move=move, link=link)
        version = Version(
            n=n,
            what=what,
            detail=detail,
            at=now(),
            count=len(images_in(target)),
            by=by,
            base=base,
        )
        data["versions"].append(version.as_dict())
        data["current"] = n
        return version

    def pick_source(self) -> int:
        """The version pick chooses from: what the current one was picked from when it is a
        pick (so picking again offers every frame, not only the ones kept), else the current."""
        current = self.get(self.current)
        return current.base if current.by == "pick" and current.base else current.n

    def picked(self, *, what: str, detail: str | None = None) -> Version:
        """The pick scratch as the next version, made from what pick chose from; edit starts
        from it."""
        with _LOCK:
            data = self._data()
            source = self.pick_source()
            version = self._add(
                data,
                self.pick_scratch(),
                what=what,
                detail=detail,
                by="pick",
                base=source,
                move=True,
            )
            data["edit_base"] = version.n
            self._write(data)
            return version

    def edited(self, cutouts: Path, *, what: str, detail: str | None = None) -> Version:
        """Edit's cutouts, as saved just now, as the next version, made on ``edit_base``."""
        with _LOCK:
            data = self._data()
            base = int(data.get("edit_base") or data["current"])
            version = self._add(data, cutouts, what=what, detail=detail, by="edit", base=base)
            self._write(data)
            return version

    def revert(self, n: int) -> Version:
        """Version ``n`` made the current again, as the next version; the ones after it stay."""
        with _LOCK:
            data = self._data()
            old = next((v for v in data["versions"] if int(v["n"]) == n), None)
            if old is None:
                raise KeyError(n)
            version = self._add(
                data,
                self.folder_of(n),
                what=f"back to v{n}",
                detail=old.get("what"),
                by="revert",
                base=old.get("base"),
                link=n != 1,
            )
            # Edit works on what the version was made on when it was an edit, else on it.
            data["edit_base"] = (
                int(old["base"]) if old.get("by") == "edit" and old.get("base") else version.n
            )
            self._write(data)
            return version

    def forget(self, n: int) -> None:
        """Drop version ``n``'s frames and its row. Not the first, not the current, and not one
        edit works on."""
        with _LOCK:
            data = self._data()
            if n == 1 or n == int(data["current"]) or n == int(data.get("edit_base") or 0):
                raise ValueError(n)
            data["versions"] = [v for v in data["versions"] if int(v["n"]) != n]
            shutil.rmtree(self.root / str(n), ignore_errors=True)
            self._write(data)

    def reset(self) -> None:
        """Forget every version after the first: the set's own frames were replaced."""
        with _LOCK:
            shutil.rmtree(self.root, ignore_errors=True)

    def adopt(self, picked: Path, cutouts: Path, cutouts_current: bool) -> None:
        """Read a set from before versions into them, once: its picks and current cutouts."""
        with _LOCK:
            if self.exists():
                return
            data = self._first()
            if images_in(picked):
                count = len(images_in(picked))
                version = self._add(
                    data, picked, what=f"picked {count}", detail=None, by="pick", base=None
                )
                data["edit_base"] = version.n
            if cutouts_current and images_in(cutouts):
                self._add(
                    data,
                    cutouts,
                    what="cut out",
                    detail=None,
                    by="edit",
                    base=int(data["edit_base"]),
                )
            self._write(data)


def _version(raw: dict) -> Version:
    return Version(
        n=int(raw["n"]),
        what=str(raw.get("what") or ""),
        detail=raw.get("detail"),
        at=raw.get("at"),
        count=int(raw.get("count") or 0),
        by=raw.get("by") or "import",
        base=int(raw["base"]) if raw.get("base") else None,
    )


def _snapshot(source: Path, target: Path, *, move: bool, link: bool = False) -> None:
    """The files directly in ``source`` (frames, their manifest, anchors) into ``target``.

    Moved when ``source`` is a scratch folder nothing else reads. Otherwise copied file by file:
    hard-linked when ``source`` is itself a version (never written again), a real copy from a
    folder a stage writes over in place (edit's cutouts), so the version keeps what it was."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if move:
        shutil.move(str(source), str(target))
        return
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(Path(source).iterdir()):
        if not path.is_file():
            continue
        destination = target / path.name
        if link:
            try:
                os.link(path, destination)
                continue
            except OSError:
                pass
        shutil.copy2(path, destination)
