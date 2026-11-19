"""Reading and atomically writing the JSON (and other) files a workbench owns.

The temp name is unique per write, so two writers racing on one file cannot
trample each other's half-written temp; whichever ``os.replace`` lands last wins
whole. Lost updates between a read and a write are the caller's lock to prevent.

A file that is there but cannot be read as a list is not the same as no file:
callers read, change and write back, so reading it as an empty list would have
the next write replace everything in it with one item. It is moved aside as
``<name>.corrupt-<time>`` first, so what was in it can still be looked at.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Generic, TypeVar, cast, overload


def _replace(tmp: Path, path: Path) -> None:
    # Windows refuses os.replace while another replace of the same target is in
    # flight, or while the target is open; the other writer finishes in microseconds,
    # so a short retry is enough. Readers here open sharing delete, and the POSIX
    # rename (below) goes ahead past them.
    for attempt in range(10):
        try:
            if not _posix_replace(tmp, path):
                os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.01 * (attempt + 1))


def write_atomic(path: Path, text: str) -> None:
    write_atomic_bytes(path, text.encode("utf-8"))


def write_atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        # Flushed to disk before the rename: without it a crash can leave the new
        # name pointing at a file that was never written (zero length on NTFS).
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _set_aside(path: Path) -> None:
    """Move an unreadable file out of the way, keeping it under a name that says why."""
    aside = path.with_name(f"{path.name}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}")
    try:
        os.replace(path, aside)
    except OSError:
        pass  # nothing more can be done; the next write replaces it as before


if os.name == "nt":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateFileW.restype = wintypes.HANDLE
    _kernel32.CreateFileW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    _GENERIC_READ = 0x80000000
    _SHARE_ALL = 0x1 | 0x2 | 0x4  # read, write and delete: a replace may go ahead meanwhile
    _OPEN_EXISTING = 3
    _INVALID = wintypes.HANDLE(-1).value

    def _open_shared(path: Path):
        handle = _kernel32.CreateFileW(
            str(path), _GENERIC_READ, _SHARE_ALL, None, _OPEN_EXISTING, 0, None
        )
        if handle == _INVALID:
            code = ctypes.get_last_error()
            raise OSError(None, ctypes.FormatError(code), str(path), code)
        return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY), "rb")

    _kernel32.SetFileInformationByHandle.restype = wintypes.BOOL
    _kernel32.SetFileInformationByHandle.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    )
    _kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _DELETE = 0x00010000
    _FILE_RENAME_INFO_EX = 22
    _REPLACE_POSIX = 0x1 | 0x2  # FILE_RENAME_FLAG_REPLACE_IF_EXISTS | _POSIX_SEMANTICS
    _NOT_SUPPORTED = (1, 50, 87, 124)  # bad function, not supported, bad parameter, bad level

    def _posix_replace(tmp: Path, path: Path) -> bool:
        """Rename ``tmp`` over ``path`` the POSIX way: done even while ``path`` is open (shared
        for delete), where ``os.replace`` is refused until it closes. False where the file
        system or Windows has no such rename (FAT, before Windows 10 1709): use os.replace."""
        target = str(path.resolve())

        class _RenameInfo(ctypes.Structure):
            _fields_ = (
                ("Flags", wintypes.DWORD),
                ("RootDirectory", wintypes.HANDLE),
                ("FileNameLength", wintypes.DWORD),
                ("FileName", wintypes.WCHAR * (len(target) + 1)),
            )

        info = _RenameInfo(_REPLACE_POSIX, None, len(target) * 2, target)
        handle = _kernel32.CreateFileW(str(tmp), _DELETE, _SHARE_ALL, None, _OPEN_EXISTING, 0, None)
        if handle == _INVALID:
            code = ctypes.get_last_error()
            raise OSError(None, ctypes.FormatError(code), str(tmp), code)
        try:
            if _kernel32.SetFileInformationByHandle(
                handle, _FILE_RENAME_INFO_EX, ctypes.byref(info), ctypes.sizeof(info)
            ):
                return True
            code = ctypes.get_last_error()
        finally:
            _kernel32.CloseHandle(handle)
        if code in _NOT_SUPPORTED:
            return False
        raise OSError(None, ctypes.FormatError(code), str(path), code)

else:

    def _open_shared(path: Path):
        return open(path, "rb")

    def _posix_replace(tmp: Path, path: Path) -> bool:
        return False  # os.replace is a POSIX rename here


def read_text_shared(path: Path) -> str:
    """A file's text, read so that a writer's ``os.replace`` of it is never refused meanwhile.

    On Windows a file opened the usual way cannot be replaced until it is closed, so a page
    polling a file made every save of it wait, retry and at last fail; and a reader that
    comes while a replace is under way is refused. The file is opened sharing delete, and a
    refusal in that moment is asked again.
    """
    for attempt in range(10):
        try:
            with _open_shared(path) as handle:
                # utf-8-sig: a file saved by an editor that writes a BOM reads the same.
                return handle.read().decode("utf-8-sig")
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.005 * (attempt + 1))
    raise AssertionError("unreachable")


# What a JSON file holds: an object or a list, of whatever JSON the file has; a reader checks
# the shape of what is inside.
JsonObject = dict[str, object]
JsonList = list[object]
Held = TypeVar("Held", JsonObject, JsonList)


def _read(path: Path, kind: type[Held]) -> Held:
    try:
        text = read_text_shared(path)
    except (FileNotFoundError, NotADirectoryError):
        return kind()
    except UnicodeDecodeError:  # not UTF-8 (an ANSI or UTF-16 save): as broken as bad JSON
        _set_aside(path)
        return kind()
    if not text.strip():
        return kind()
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, kind):
        _set_aside(path)
        return kind()
    return data


@overload
def read_json(path: Path, kind: type[JsonObject] = ...) -> JsonObject: ...
@overload
def read_json(path: Path, kind: type[JsonList]) -> JsonList: ...
def read_json(path: Path, kind: type[JsonObject] | type[JsonList] = dict) -> JsonObject | JsonList:
    """A JSON file's object (or list, ``kind``) for a reader that only looks: empty when the file
    is missing, unreadable, broken or of the other shape. Unlike ``JsonFile`` nothing is set
    aside, since nothing read here is written back."""
    try:
        data = json.loads(read_text_shared(Path(path)))
    except (OSError, ValueError):
        return kind()
    return cast("JsonObject | JsonList", data) if isinstance(data, kind) else kind()


class JsonFile(Generic[Held]):
    """One JSON file holding a list or an object, read fresh and written atomically.

    A file that holds anything else (broken JSON, the other shape) is set aside as
    ``<name>.corrupt-<time>`` and reads as empty. A file that cannot be read at all
    (locked, no permission) raises, since an empty answer would be written back.
    ``update`` is the read-change-write that holds the file's lock for all three.
    """

    @overload
    def __init__(
        self: JsonFile[JsonObject],
        path: Path,
        kind: type[JsonObject] = ...,
        *,
        indent: int = 2,
        sort_keys: bool = False,
    ) -> None: ...
    @overload
    def __init__(
        self: JsonFile[JsonList],
        path: Path,
        kind: type[JsonList],
        *,
        indent: int = 2,
        sort_keys: bool = False,
    ) -> None: ...
    def __init__(
        self,
        path: Path,
        kind: type[JsonObject] | type[JsonList] = dict,
        *,
        indent: int = 2,
        sort_keys: bool = False,
    ) -> None:
        if kind not in (dict, list):
            raise ValueError("a JSON file holds a dict or a list")
        self.path = Path(path)
        self.kind: type[Held] = cast("type[Held]", kind)
        self.indent = indent
        self.sort_keys = sort_keys
        self._lock = threading.RLock()

    def read(self) -> Held:
        return _read(self.path, self.kind)

    def write(self, value: object) -> None:
        write_atomic(self.path, json.dumps(value, indent=self.indent, sort_keys=self.sort_keys))

    def update(self, change: Callable[[Held], Held | None]) -> Held:
        """Fold ``change(value)`` in: it returns the new value, or None to keep editing in place."""
        with self._lock:
            value = self.read()
            result = change(value)
            value = value if result is None else result
            self.write(value)
            return value
