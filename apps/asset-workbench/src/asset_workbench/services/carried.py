"""Files and folders carried to new names or places, all of them or none.

On one drive each is renamed, nothing else: ``shutil.move`` falls back to copying and deleting when
a rename is refused (a file open in another program), which leaves the refused folder half gone. To
another drive each is copied, and the originals go only once the caller's work is done. A folder is
renamed also while a file of it is read for a moment (``workbench_fs``). When a step
or the caller's work fails, what was renamed goes back and what was copied is deleted.
"""

from __future__ import annotations

import errno
import logging
import os
import shutil
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

from workbench_fs import current

log = logging.getLogger(__name__)


@contextmanager
def carried(moves: Iterable[tuple[Path, Path]]) -> Iterator[None]:
    """Each ``(from, to)`` carried, for as long as what runs inside succeeds. Whatever it changes
    in what was carried is its own to put back before it raises."""
    done: list[tuple[Path, Path, bool]] = []
    try:
        for source, target in moves:
            target.parent.mkdir(parents=True, exist_ok=True)
            done.append((source, target, _carry(source, target)))
        yield
    except BaseException:
        for source, target, copied in reversed(done):
            _put_back(source, target, copied)
        raise
    for source, _, copied in done:
        if copied:
            _delete(source)


def _carry(source: Path, target: Path) -> bool:
    """Rename ``source`` to ``target``, or copy it when that is on another drive. Whether it was
    copied."""
    try:
        _rename(source, target)
        return False
    except OSError as refused:
        if refused.errno != errno.EXDEV:
            raise
    if os.path.lexists(target):
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(target))
    try:
        if source.is_dir() and not source.is_symlink():
            shutil.copytree(source, target, symlinks=True)
        else:
            shutil.copy2(source, target, follow_symlinks=False)
    except BaseException:
        _delete(target)
        raise
    return True


def _rename(source: Path, target: Path) -> None:
    if source.is_dir():
        current().move_folder(source, target)
    else:
        source.rename(target)


def _put_back(source: Path, target: Path, copied: bool) -> None:
    if copied:
        _delete(target)
        return
    try:
        _rename(target, source)
    except OSError as error:  # the rest still goes back; where this one is, is said
        log.error("could not put %s back at %s: %s", target, source, error)


def _delete(path: Path) -> None:
    """Delete a copy, or an original already copied; what cannot be deleted is left and said."""
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)
    else:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    if os.path.lexists(path):
        log.warning("could not delete all of %s", path)
