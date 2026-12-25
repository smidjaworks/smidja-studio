"""Windows: names compared in any case, ``%NAME%``, and files read and replaced so that neither
stops the other.

On Windows a file opened the usual way cannot be replaced until it is closed, so a page polling a
file made every save of it wait, retry and at last fail; and a reader that came while a replace
was under way was refused. So a file is read sharing delete, a replace is a POSIX rename, and
either one refused for a moment is asked again.

The system calls (``kernel32``, ``msvcrt``) are reached where they are used, so this module loads
on any system.
"""

from __future__ import annotations

import ctypes
import ntpath
import os
import re
import time
from collections.abc import Callable, Mapping
from ctypes import wintypes
from functools import cache
from pathlib import Path
from typing import TypeVar

from .system import FileSystem

_VARIABLE = re.compile(r"%([^%]+)%")
_DRIVE_PATH = re.compile(r"/[A-Za-z]:")

_GENERIC_READ = 0x80000000
_DELETE = 0x00010000
_SHARE_ALL = 0x1 | 0x2 | 0x4  # read, write and delete: a replace may go ahead meanwhile
_OPEN_EXISTING = 3
_INVALID = wintypes.HANDLE(-1).value
_FILE_RENAME_INFO_EX = 22
_REPLACE_POSIX = 0x1 | 0x2  # FILE_RENAME_FLAG_REPLACE_IF_EXISTS | _POSIX_SEMANTICS
# Bad function, a link to another drive, not supported, bad parameter, bad level.
_NOT_SUPPORTED = (1, 17, 50, 87, 124)

TRIES = 10
Answer = TypeVar("Answer")


class Windows(FileSystem):
    name = "win32"
    folds_case = True

    def fold(self, text: str) -> str:
        return ntpath.normcase(text)

    def home(self, env: Mapping[str, str]) -> Path:
        return Path(env["USERPROFILE"]) if env.get("USERPROFILE") else Path.home()

    def expand(self, text: str, env: Mapping[str, str]) -> str:
        # Windows' names are in any case, but a mapping's are not.
        upper = {name.upper(): value for name, value in env.items()}
        return _VARIABLE.sub(lambda m: upper.get(m.group(1).upper(), m.group(0)), text)

    def from_url(self, host: str, path: str) -> str:
        if host:
            return f"//{host}{path}"
        return path[1:] if _DRIVE_PATH.match(path) else path

    def replace(self, temp: Path, path: Path) -> None:
        # Another replace of the same file finishes in microseconds, so a short wait is enough.
        def once() -> None:
            if not _posix_replace(temp, path):
                os.replace(temp, path)

        _asked_again(once, wait=0.01)

    def move_folder(self, folder: Path, target: Path) -> None:
        # Refused while any file in it is open, however it is shared.
        _asked_again(lambda: os.rename(folder, target), wait=0.01)

    def read_bytes(self, path: Path) -> bytes:
        return _asked_again(lambda: _read_shared(path), wait=0.005)


def _asked_again(ask: Callable[[], Answer], *, wait: float) -> Answer:
    """``ask()``, asked again a little later each time Windows refuses it for the moment."""
    for attempt in range(1, TRIES):
        try:
            return ask()
        except PermissionError:
            time.sleep(wait * attempt)
    return ask()


@cache
def _kernel32() -> ctypes.WinDLL:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    kernel32.SetFileInformationByHandle.restype = wintypes.BOOL
    kernel32.SetFileInformationByHandle.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    )
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    return kernel32


def _refused(path: Path, code: int) -> OSError:
    return OSError(None, ctypes.FormatError(code), str(path), code)


def _open(path: Path, access: int) -> int:
    """A handle on ``path`` that shares everything, so a rename over it may go ahead."""
    handle = _kernel32().CreateFileW(str(path), access, _SHARE_ALL, None, _OPEN_EXISTING, 0, None)
    if handle == _INVALID:
        raise _refused(path, ctypes.get_last_error())
    return handle


def _read_shared(path: Path) -> bytes:
    import msvcrt

    number = msvcrt.open_osfhandle(_open(path, _GENERIC_READ), os.O_RDONLY)
    with os.fdopen(number, "rb") as handle:
        return handle.read()


def _posix_replace(temp: Path, path: Path) -> bool:
    """Rename ``temp`` over ``path`` the POSIX way: done even while ``path`` is open (shared for
    delete), where ``os.replace`` is refused until it closes. False where the file system or
    Windows has no such rename (FAT, before Windows 10 1709): use ``os.replace``."""
    target = str(path.resolve())
    # In UTF-16 units, as Windows counts: a character outside the BMP (an emoji) takes two.
    units = len(target.encode("utf-16-le", "surrogatepass")) // 2

    class RenameInfo(ctypes.Structure):
        _fields_ = (
            ("Flags", wintypes.DWORD),
            ("RootDirectory", wintypes.HANDLE),
            ("FileNameLength", wintypes.DWORD),
            ("FileName", wintypes.WCHAR * (units + 1)),
        )

    info = RenameInfo(_REPLACE_POSIX, None, units * 2, target)
    kernel32 = _kernel32()
    handle = _open(temp, _DELETE)
    try:
        if kernel32.SetFileInformationByHandle(
            handle, _FILE_RENAME_INFO_EX, ctypes.byref(info), ctypes.sizeof(info)
        ):
            return True
        code = ctypes.get_last_error()
    finally:
        kernel32.CloseHandle(handle)
    if code in _NOT_SUPPORTED:
        return False
    raise _refused(path, code)
