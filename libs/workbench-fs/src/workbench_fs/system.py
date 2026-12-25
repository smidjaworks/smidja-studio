"""The file system as a workbench asks it: one interface, an adapter per system.

``FileSystem`` holds everything that is the same on every system and leaves open only what is
not: how two spellings of a path compare, what a typed variable and a ``file://`` address look
like, where the person's home is, and how a file takes another's place while someone reads it.
``windows.Windows`` and ``posix.Posix`` fill those in. Both load on any system, so each one's
pure answers are tested everywhere.

Reading, listing, copying and deleting are not here: ``pathlib`` and ``shutil`` already do those
alike on every system.
"""

from __future__ import annotations

import os
import shutil
import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from pathlib import Path, PurePath, PurePosixPath
from urllib.parse import unquote

_FILE_URL = "file://"
_QUOTES = "\"'"


class FileSystem(ABC):
    """One system's files. ``name`` is its ``sys.platform``."""

    name: str
    # Whether two names that differ only in case are one file here.
    folds_case: bool

    # ---- comparing paths --------------------------------------------------------

    @abstractmethod
    def fold(self, text: str) -> str:
        """``text`` as this system compares paths: in any case on Windows, as it is elsewhere."""

    def key(self, path: str | Path) -> str:
        """One spelling per place, to compare or look up by: resolved (links followed) and
        folded. A path that cannot be resolved is folded as it is."""
        try:
            return self.fold(str(Path(path).resolve()))
        except (OSError, TypeError, ValueError):
            return self.fold(str(path))

    def same(self, one: str | Path, other: str | Path) -> bool:
        """Whether two paths are one file or folder (``key`` of each)."""
        return self.key(one) == self.key(other)

    def relative(self, path: PurePath, folder: PurePath) -> PurePosixPath | None:
        """``path`` from ``folder`` when it is inside it (``.`` when it is it), else None. By the
        words alone: the disk is not asked, so a caller resolves first where links matter."""
        parts = [self.fold(part) for part in path.parts]
        base = [self.fold(part) for part in folder.parts]
        if parts[: len(base)] != base:
            return None
        return PurePosixPath(*path.parts[len(base) :])

    # ---- a path as a person typed it --------------------------------------------

    @abstractmethod
    def home(self, env: Mapping[str, str]) -> Path:
        """The person's own folder, which a typed ``~`` stands for."""

    @abstractmethod
    def expand(self, text: str, env: Mapping[str, str]) -> str:
        """``text`` with this system's variables filled in (``%NAME%`` on Windows, ``$NAME`` and
        ``${NAME}`` elsewhere); one that is not set stays as it was typed."""

    @abstractmethod
    def from_url(self, host: str, path: str) -> str:
        """The path a ``file://`` address names, from its host and its path (already unquoted)."""

    def typed(self, text: str, env: Mapping[str, str] | None = None) -> Path:
        """The path a person typed or pasted: spaces round it and quotes round it dropped, a
        ``file://`` address read, variables filled in and a leading ``~`` as their own folder.
        An empty text is ``.``, as ``Path("")`` is: a caller that needs one asks first."""
        env = os.environ if env is None else env
        said = text.strip()
        if len(said) > 1 and said[0] == said[-1] and said[0] in _QUOTES:
            said = said[1:-1]
        if said[: len(_FILE_URL)].lower() == _FILE_URL:
            host, slash, rest = said[len(_FILE_URL) :].partition("/")
            return Path(self.from_url("" if host == "localhost" else host, unquote(slash + rest)))
        said = self.expand(said, env)
        if said == "~" or said.startswith(("~/", "~\\")):
            return self.home(env) / said[2:]
        return Path(said)

    # ---- files written whole ----------------------------------------------------

    @abstractmethod
    def replace(self, temp: Path, path: Path) -> None:
        """Rename ``temp`` over ``path``, whoever is reading or replacing it meanwhile."""

    @abstractmethod
    def read_bytes(self, path: Path) -> bytes:
        """What ``path`` holds, read so that a ``replace`` of it is not refused meanwhile."""

    @abstractmethod
    def move_folder(self, folder: Path, target: Path) -> None:
        """Rename ``folder`` to ``target``, which is not there, also while a file of it is read for
        a moment."""

    def read_text(self, path: Path) -> str:
        """``read_bytes`` as UTF-8. A file saved by an editor that writes a BOM reads the same."""
        return self.read_bytes(path).decode("utf-8-sig")

    def write_bytes(self, path: Path, data: bytes) -> None:
        """Write ``path`` whole or not at all, its folder made if missing: a temporary file beside
        it, flushed to disk, then renamed over it. The temp name is unique per write, so two
        writers racing on one file cannot trample each other's half-written temp."""

        def fill(temp: Path) -> None:
            with open(temp, "wb") as handle:
                handle.write(data)
                _to_disk(handle.fileno(), handle.flush)

        self._whole(path, fill)

    def write_text(self, path: Path, text: str) -> None:
        """``write_bytes`` of ``text`` in UTF-8, its line endings as they are."""
        self.write_bytes(path, text.encode("utf-8"))

    def copy(self, source: Path, target: Path) -> None:
        """Copy ``source`` over ``target`` (times and all, as ``shutil.copy2``), whole or not at
        all."""

        def fill(temp: Path) -> None:
            shutil.copy2(source, temp)
            with open(temp, "rb+") as handle:
                _to_disk(handle.fileno(), handle.flush)

        self._whole(target, fill)

    def _whole(self, path: Path, fill: Callable[[Path], None]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            fill(temp)
            self.replace(temp, path)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise


def _to_disk(number: int, flush: Callable[[], None]) -> None:
    # Before the rename: without it a crash can leave the new name pointing at a file that was
    # never written (zero length on NTFS).
    flush()
    os.fsync(number)
