"""Other programs an image can be opened in: which are installed, and starting one on a copy.

A program is data, an ``EditorSpec``: a name, the executable's file name, and the directories it
is usually installed in. The ones built in (Aseprite, Clip Studio Paint, Photoshop, GIMP, Krita,
Paint.NET) are joined by whatever the user lists in ``editors.yaml`` beside ``editors.json``,
which is theirs to edit by hand and never written here::

    search_dirs:            # looked in for every program, besides Program Files and the like
      - D:\\Tools
    programs:
      - name: GIMP
        exe: gimp-2.10.exe
        search_dirs: ["GIMP */bin"]   # globs under each root, or absolute
        args: ["{file}"]              # optional; {file} is the copy
        mark: Gi                      # optional badge text
        opens: [png, jpg, psd, xcf]   # optional; the file types it is offered for

What a program opens is said by extension, with or without the dot; ``"*"`` is any file.
Without ``opens`` a program is offered for the common pictures (``PICTURES``: png, jpg,
webp, bmp, gif, tga, tiff), and one that replaces a built-in keeps the built-in's list. The
page offers a program only for the files it opens, and the server refuses to start one on
any other (``editor.cannot_open``), so a clip is never handed to a paint program.

A ``search_dirs`` entry ending in ``.exe`` is a whole file glob rather than a directory, for a
program whose executable is named differently in another place. A program with the id of a
built-in one replaces it. Where a program is looked for, in order: the Windows registry's App
Paths, its ``search_dirs`` under every root (Program Files, the local Programs folder and the
yaml's own ``search_dirs``), Steam's libraries, then ``PATH``. A path the user sets by hand in
the page wins over what was found.

An image is opened as a *copy* in the workbench home, never the file itself: a render's file
and its cached thumbnail belong to the gallery, and a program saving over them would leave
both telling different stories. What is edited there is the user's to bring back.
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypedDict

import yaml

from sprite_workbench.web.errors import Invalid
from workbench_core import JsonFile


class Revealed(TypedDict):
    """What `EditorService.reveal` showed: the file's name and the folder it is in."""

    file: str
    folder: str


# Copies kept in the home before the oldest are deleted.
KEEP_COPIES = 50

# What a program in editors.yaml that says nothing of ``opens`` is offered for: the pictures
# nearly every paint program reads.
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tga", ".tif", ".tiff")
# In ``opens``, any file at all.
ANY = "*"

STARTER = """\
# Programs the "open in" menu can start, besides the ones built in
# (Aseprite, Clip Studio Paint, Photoshop, GIMP, Krita, Paint.NET).
# Edit this file, then press detect in settings > programs.
#
# search_dirs:               # looked in for every program
#   - D:\\Tools
#
# programs:
#   - name: Affinity Photo    # the id is made from the name
#     exe: Photo.exe
#     search_dirs:            # globs under each search root, or absolute;
#       - Affinity/Photo*     # one ending in .exe is a whole file glob
#     args: ["{file}"]        # optional; {file} is the copy
#     mark: Af                # optional two-letter badge
#     opens: [png, jpg, psd, afphoto]   # optional; the file types it is offered for:
#                                       # extensions, or "*" for any file. Without it,
#                                       # png, jpg, webp, bmp, gif, tga and tiff
"""


def _exts(words: str) -> tuple[str, ...]:
    """``"png jpg"`` as ``(".png", ".jpg")``."""
    return tuple(f".{word}" for word in words.split())


@dataclass(frozen=True)
class EditorSpec:
    id: str
    name: str
    exe: str
    # Directory globs under a search root (Program Files and the like), newest version last
    # once sorted; the executable is looked for inside each. Absolute ones stand on their own.
    search_dirs: tuple[str, ...] = ()
    # Folders under a Steam library's ``steamapps/common``.
    steam: tuple[str, ...] = ()
    # The command after the program; ``{file}`` is the copy of the image.
    args: tuple[str, ...] = ("{file}",)
    # Badge text on the open button; made from the name when empty.
    mark: str = ""
    builtin: bool = False
    # The file types it opens, as lower-case extensions with the dot (or ``ANY``); empty when
    # nothing was said, which is ``PICTURES``.
    opens: tuple[str, ...] = ()

    @property
    def accepts(self) -> tuple[str, ...]:
        """The extensions it is offered for."""
        return self.opens or PICTURES

    def can_open(self, path: Path | str) -> bool:
        return ANY in self.accepts or Path(path).suffix.lower() in self.accepts

    @property
    def badge(self) -> str:
        if self.mark:
            return self.mark
        words = re.findall(r"[A-Za-z0-9]+", self.name)
        if len(words) > 1:
            return words[0][0].upper() + words[1][0].lower()
        return words[0][:2].capitalize() if words else "?"


BUILTIN: tuple[EditorSpec, ...] = (
    EditorSpec(
        "aseprite",
        "Aseprite",
        "Aseprite.exe",
        ("Aseprite", "Aseprite*"),
        steam=("Aseprite",),
        mark="As",
        builtin=True,
        # Its own documents and the formats it imports (psd since 1.3); no video.
        opens=_exts("ase aseprite png gif jpg jpeg webp bmp tga ico pcx pcc flc fli qoi psd"),
    ),
    EditorSpec(
        "clip-studio-paint",
        "Clip Studio Paint",
        "CLIPStudioPaint.exe",
        (
            "CELSYS/CLIP STUDIO*/CLIP STUDIO PAINT",
            "CELSYS/CLIP STUDIO PAINT",
            "CLIP STUDIO PAINT",
            "CELSYS/CLIP STUDIO*/CLIP STUDIO/CLIPStudio.exe",
        ),
        mark="Cs",
        builtin=True,
        # File > open: its own documents, Photoshop's and the common pictures. A movie is only
        # imported into an animation from inside, never opened from the command line; no gif.
        opens=_exts("clip lip cmc png jpg jpeg bmp tif tiff tga psd psb webp"),
    ),
    EditorSpec(
        "photoshop",
        "Photoshop",
        "Photoshop.exe",
        ("Adobe/Adobe Photoshop*", "Adobe/Photoshop*"),
        mark="Ps",
        builtin=True,
        # Pictures, and a clip as a video layer on its timeline.
        opens=_exts(
            "psd psb png jpg jpeg jpe gif bmp dib tif tiff tga webp avif heic exr hdr"
            " pbm pgm ppm pcx mp4 m4v mov avi"
        ),
    ),
    EditorSpec(
        "gimp",
        "GIMP",
        "gimp-*.exe",
        ("GIMP*/bin", "GIMP*"),
        mark="Gi",
        builtin=True,
        # GIMP 2.10 and 3; no video or sound.
        opens=_exts(
            "xcf png jpg jpeg jpe gif bmp tif tiff tga webp psd ico pcx pbm pgm ppm pnm"
            " xpm svg dds exr hdr heic heif avif jxl qoi ora"
        ),
    ),
    EditorSpec(
        "krita",
        "Krita",
        "krita.exe",
        ("Krita*/bin", "Krita*"),
        steam=("Krita",),
        mark="Kr",
        builtin=True,
        # A video is imported as animation from inside, not opened from the command line.
        opens=_exts(
            "kra ora png jpg jpeg gif bmp tif tiff tga webp psd xcf exr heic heif avif jxl"
            " ico pbm pgm ppm svg qoi"
        ),
    ),
    EditorSpec(
        "paint-net",
        "Paint.NET",
        "paintdotnet.exe",
        ("paint.net", "Paint.NET*"),
        mark="Pn",
        builtin=True,
        # Without plugins: no psd.
        opens=_exts(
            "pdn png jpg jpeg jpe jfif gif bmp dib tif tiff tga webp heic avif dds ico jxl qoi"
        ),
    ),
)
BY_ID = {spec.id: spec for spec in BUILTIN}

Finder = Callable[[], "dict[str, Path]"]
# A command as its words, or (Windows only) one command line said as it is.
Launcher = Callable[[list[str] | str], None]


def reveal_command(path: Path, platform: str = sys.platform) -> list[str] | str:
    """What shows ``path`` in the file manager: selected in Explorer or the Finder, else its folder."""
    if platform == "win32":
        # One command line said as it is: Explorer splits its own arguments on commas, so the path
        # is always quoted (list2cmdline quotes only a space, and a,b.png would open Documents).
        return f'explorer /select,"{path}"'
    if platform == "darwin":
        return ["open", "-R", str(path)]
    return ["xdg-open", str(path.parent)]


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _strings(value) -> tuple[str, ...] | None:
    """A list of non-empty strings, or ``None`` when ``value`` is anything else."""
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        return None
    return tuple(v.strip() for v in value)


def _opens(value) -> tuple[str, ...] | None:
    """``opens`` from the yaml as extensions with the dot (``png``, ``.PNG`` and ``*.png`` are
    all ``.png``), ``("*",)`` for any file, ``()`` when absent; ``None`` when it is not a list of
    extensions."""
    words = _strings(value)
    if words is None:
        return None
    found: list[str] = []
    for word in words:
        word = word.lower()
        if word != ANY:
            word = "." + word.removeprefix("*").removeprefix(".")
            if not re.fullmatch(r"\.[a-z0-9]+", word):
                return None
        if word not in found:
            found.append(word)
    return (ANY,) if ANY in found else tuple(found)


def read_config(path: Path) -> tuple[list[EditorSpec], list[str], list[str]]:
    """``(programs, search_dirs, problems)`` from the user's yaml. Never raises: a missing
    file is empty, and what cannot be read is skipped and said in ``problems``."""
    data, problems = _load_yaml(Path(path))
    if data is None:
        return [], [], problems
    dirs = _strings(data.get("search_dirs"))
    if dirs is None:
        problems.append("search_dirs must be a list of directories")
        dirs = ()
    entries = data.get("programs")
    if entries is not None and not isinstance(entries, list):
        problems.append("programs must be a list")
        entries = []
    programs: list[EditorSpec] = []
    for number, entry in enumerate(entries or [], start=1):
        spec, problem = _program(number, entry)
        if problem:
            problems.append(problem)
        if spec is not None:
            programs.append(spec)
    return programs, list(dirs), problems


def _load_yaml(path: Path) -> tuple[dict | None, list[str]]:
    """The yaml's top mapping, or ``None`` and why not (nothing said for a missing or empty file)."""
    name = path.name
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, []
    except OSError as error:
        return None, [f"{name}: {error}"]
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        return None, [f"{name} is not valid yaml: {error}"]
    if data is None:
        return None, []
    if not isinstance(data, dict):
        return None, [f"{name}: expected search_dirs and programs at the top"]
    return data, []


def _program(number: int, entry: object) -> tuple[EditorSpec | None, str | None]:
    """One ``programs`` entry as a spec, or ``None`` and what is wrong with it."""
    if not isinstance(entry, dict):
        return None, f"programs[{number}] must be a mapping"
    label, exe = entry.get("name"), entry.get("exe")
    if not isinstance(label, str) or not _slug(label):
        return None, f"programs[{number}] needs a name"
    if not isinstance(exe, str) or not exe.strip():
        return None, f"{label} needs an exe"
    where, steam, args = (_strings(entry.get(k)) for k in ("search_dirs", "steam", "args"))
    if where is None or steam is None or args is None:
        return None, f"{label}: search_dirs, steam and args must be lists of text"
    opens = _opens(entry.get("opens"))
    if opens is None:
        return None, f'{label}: opens must be a list of extensions (png, jpg) or "*"'
    mark = entry.get("mark")
    spec = EditorSpec(
        _slug(label),
        label.strip(),
        exe.strip(),
        where,
        steam,
        args or ("{file}",),
        mark.strip() if isinstance(mark, str) else "",
        opens=opens,
    )
    return spec, None


def merge(user: list[EditorSpec]) -> list[EditorSpec]:
    """The built-in programs with the user's added, theirs replacing a built-in of the same id.
    One that replaces a built-in and says nothing of what it opens keeps the built-in's list."""
    specs = {spec.id: spec for spec in BUILTIN}
    for spec in user:
        same = BY_ID.get(spec.id)
        specs[spec.id] = replace(spec, opens=same.opens) if same and not spec.opens else spec
    return list(specs.values())


def _expand(text: str, env: dict) -> str:
    return re.sub(r"%([^%]+)%", lambda m: env.get(m.group(1).upper(), m.group(0)), text)


def _roots(env: dict) -> list[Path]:
    roots = []
    for name in ("PROGRAMFILES", "PROGRAMW6432", "PROGRAMFILES(X86)"):
        if env.get(name):
            roots.append(Path(env[name]))
    if env.get("LOCALAPPDATA"):
        roots.append(Path(env["LOCALAPPDATA"]) / "Programs")
    return roots


def _steam_commons(roots: list[Path]) -> list[Path]:
    """Every ``steamapps/common`` folder: the default install and the libraries it lists."""
    libraries: list[Path] = []
    for root in roots:
        steam = root / "Steam"
        libraries.append(steam)
        try:
            text = (steam / "steamapps" / "libraryfolders.vdf").read_text(
                encoding="utf-8", errors="replace"
            )
        except OSError:
            continue
        for found in re.findall(r'"path"\s+"([^"]+)"', text):
            libraries.append(Path(found.replace("\\\\", "\\")))
    return [lib / "steamapps" / "common" for lib in libraries]


def _wild(text: str) -> bool:
    return any(c in text for c in "*?[")


def _app_path(exe: str) -> Path | None:
    """The path Windows recorded for ``exe`` when it was installed, if it did."""
    if sys.platform != "win32" or _wild(exe):
        return None
    import winreg

    key = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, key) as opened:
                value, _ = winreg.QueryValueEx(opened, "")
        except OSError:
            continue
        path = Path(str(value).strip('"'))
        if path.is_file():
            return path
    return None


def _newest(pattern: str) -> Path | None:
    """The file a glob finds with the highest name, so the newest version."""
    hits = sorted(Path(p) for p in glob.glob(pattern) if Path(p).is_file())
    return hits[-1] if hits else None


def _candidate(base: Path, entry: str, exe: str) -> str:
    """The glob for one ``search_dirs`` entry under ``base``: a directory holding ``exe``,
    or a whole file glob when the entry names an executable itself."""
    if entry.lower().endswith(".exe"):
        return str(base / entry)
    return str(base / entry / exe)


def find(
    spec: EditorSpec,
    env: dict | None = None,
    which=shutil.which,
    app_path=_app_path,
    extra_dirs: tuple[str, ...] | list[str] = (),
) -> Path | None:
    """Where ``spec`` is installed, or ``None``.

    ``extra_dirs`` are the user's own search roots: the spec's directories are tried under
    them as under Program Files, and so are the folders directly in them.
    """
    # Windows names are case-insensitive, but a dict is not: upper-case them once.
    env = {name.upper(): value for name, value in (os.environ if env is None else env).items()}
    recorded = app_path(spec.exe)
    if recorded is not None:
        return recorded
    roots = _roots(env)
    extra = [Path(_expand(d, env)) for d in extra_dirs]
    for pattern in _patterns(spec, env, roots, extra):
        hit = _newest(pattern)
        if hit:
            return hit
    on_path = None if _wild(spec.exe) else which(spec.exe)
    return Path(on_path) if on_path else None


def _patterns(spec: EditorSpec, env: dict, roots: list[Path], extra: list[Path]):
    """The globs ``find`` tries, in order: the spec's folders under each root, its absolute
    folders, the user's own roots and what is directly in them, then Steam's libraries."""
    for root in [*roots, *extra]:
        for entry in spec.search_dirs:
            yield _candidate(root, entry, spec.exe)
    for entry in spec.search_dirs:
        expanded = _expand(entry, env)
        if Path(expanded).is_absolute():
            yield expanded if expanded.lower().endswith(".exe") else str(Path(expanded) / spec.exe)
    for root in extra:
        for inside in ("", "*", "*/bin"):
            yield str(root / inside / spec.exe)
    for common in _steam_commons(roots):
        for folder in spec.steam:
            yield str(common / folder / spec.exe)


def find_all(specs=BUILTIN, extra_dirs=()) -> dict[str, Path]:
    """Every given program that is installed, by id."""
    found = {}
    for spec in specs:
        path = find(spec, extra_dirs=extra_dirs)
        if path is not None:
            found[spec.id] = path
    return found


def launch(argv: list[str] | str) -> None:
    """Start a program and leave it running on its own, whatever happens to the workbench.

    On Windows it leaves the desktop window's job too (CREATE_BREAKAWAY_FROM_JOB), so quitting the
    app does not kill an editor with unsaved work; a job that forbids leaving refuses that flag,
    and the program then starts inside it.
    """
    if sys.platform != "win32":
        _start(argv, 0)
        return
    detached = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        _start(argv, detached | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except PermissionError:
        _start(argv, detached)


def _start(argv: list[str] | str, flags: int) -> None:
    subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=flags,
    )


class EditorService:
    """The programs found at startup, the user's own choices about them, and opening an image."""

    def __init__(
        self, path: Path, *, finder: Finder | None = None, launcher: Launcher = launch
    ) -> None:
        self.path = Path(path)
        # The user's hand-edited list of programs and search directories, beside the state.
        self.config = self.path.with_name("editors.yaml")
        self.copies = self.path.with_name("opened")
        self._finder = finder
        self._launcher = launcher
        self._lock = threading.Lock()
        self._found: dict[str, Path] = {}
        self._specs: dict[str, EditorSpec] = {s.id: s for s in BUILTIN}
        self._extra: list[str] = []
        self._problems: list[str] = []
        self._starter()
        self.scan()

    def _starter(self) -> None:
        """Leave a commented ``editors.yaml`` to edit, when there is none yet."""
        try:
            if not self.config.exists():
                self.config.parent.mkdir(parents=True, exist_ok=True)
                self.config.write_text(STARTER, encoding="utf-8")
        except OSError:
            pass

    def _reload(self) -> None:
        """Read the yaml again; its programs join the built-in ones."""
        user, extra, problems = read_config(self.config)
        self._specs = {s.id: s for s in merge(user)}
        self._extra = extra
        self._problems = problems

    # What the user chose: {"paths": {id: str}, "hidden": [id]}.
    def _state(self) -> dict:
        data = JsonFile(self.path, sort_keys=True).read()
        paths = data.get("paths")
        hidden = data.get("hidden")
        return {
            "paths": {
                k: v
                for k, v in (paths if isinstance(paths, dict) else {}).items()
                if k in self._specs and isinstance(v, str)
            },
            "hidden": [k for k in (hidden if isinstance(hidden, list) else []) if k in self._specs],
        }

    def _write(self, state: dict) -> None:
        JsonFile(self.path, sort_keys=True).write(state)

    def _search(self) -> dict[str, Path]:
        if self._finder is not None:
            return self._finder()
        return find_all(list(self._specs.values()), self._extra)

    def _known(self, editor_id: str) -> EditorSpec:
        spec = self._specs.get(editor_id)
        if spec is None:
            raise Invalid("editor.unknown", "no such editor: {id}", id=editor_id)
        return spec

    def scan(self) -> list[dict]:
        """Read ``editors.yaml`` again and look again for the installed programs."""
        with self._lock:
            self._reload()
            found = self._search()
            self._found = {k: Path(v) for k, v in found.items() if k in self._specs}
        return self.listing()

    def scan_one(self, editor_id: str) -> list[dict]:
        """Look again for one program, leaving what was found for the others as it was."""
        with self._lock:
            self._reload()
            self._known(editor_id)
            found = self._search().get(editor_id)
            if found is None:
                self._found.pop(editor_id, None)
            else:
                self._found[editor_id] = Path(found)
        return self.listing()

    def _resolve(self, editor_id: str, state: dict) -> tuple[Path | None, str | None]:
        chosen = state["paths"].get(editor_id)
        if chosen and Path(chosen).is_file():
            return Path(chosen), "set"
        found = self._found.get(editor_id)
        if found is not None and found.is_file():
            return found, "found"
        return None, None

    def listing(self) -> list[dict]:
        """Every known program, found or not, with where it is and whether it is shown."""
        with self._lock:
            state = self._state()
            rows = []
            for spec in self._specs.values():
                path, source = self._resolve(spec.id, state)
                rows.append(
                    {
                        "id": spec.id,
                        "name": spec.name,
                        "mark": spec.badge,
                        "builtin": spec.builtin,
                        "opens": list(spec.accepts),
                        "found": path is not None,
                        "path": str(path) if path else None,
                        "source": source,
                        "shown": spec.id not in state["hidden"],
                        # A path set by hand that has since gone, so the page can say so.
                        "set_path": state["paths"].get(spec.id),
                    }
                )
            return rows

    def settings(self) -> dict:
        """Where the user's list lives and what in it could not be used."""
        with self._lock:
            return {"file": str(self.config), "problems": list(self._problems)}

    def set_path(self, editor_id: str, path: str | None) -> list[dict]:
        """Use ``path`` for a program (``None`` goes back to the one found)."""
        with self._lock:
            self._known(editor_id)
            state = self._state()
            if path is None or not path.strip():
                state["paths"].pop(editor_id, None)
            else:
                chosen = Path(path.strip().strip('"'))
                if not chosen.is_file():
                    raise Invalid("editor.not_a_file", "{path} is not a file", path=chosen)
                if sys.platform == "win32" and chosen.suffix.lower() != ".exe":
                    raise Invalid(
                        "editor.not_a_program", "{name} is not a program (.exe)", name=chosen.name
                    )
                state["paths"][editor_id] = str(chosen)
            self._write(state)
        return self.listing()

    def set_shown(self, editor_id: str, shown: bool) -> list[dict]:
        with self._lock:
            self._known(editor_id)
            state = self._state()
            hidden = [h for h in state["hidden"] if h != editor_id]
            if not shown:
                hidden.append(editor_id)
            state["hidden"] = hidden
            self._write(state)
        return self.listing()

    def open(self, editor_id: str, source: Path) -> dict:
        """Start a program on a copy of ``source``; says which program and which copy."""
        with self._lock:
            spec = self._known(editor_id)
            program, _ = self._resolve(editor_id, self._state())
        if program is None:
            raise Invalid(
                "editor.not_found", "{name} was not found; set its path in settings", name=spec.name
            )
        source = Path(source)
        if not source.is_file():
            raise FileNotFoundError(str(source))
        if not spec.can_open(source):
            raise Invalid(
                "editor.cannot_open",
                "{name} does not open {file}",
                name=spec.name,
                file=source.name,
            )
        self.copies.mkdir(parents=True, exist_ok=True)
        copy = self.copies / f"{source.stem}-{uuid.uuid4().hex[:8]}{source.suffix}"
        shutil.copy2(source, copy)
        try:
            self._launcher([str(program), *(a.replace("{file}", str(copy)) for a in spec.args)])
        except OSError as error:
            copy.unlink(missing_ok=True)
            raise OSError(f"could not start {spec.name}: {error}") from error
        self._prune()
        return {"editor": spec.name, "file": copy.name, "folder": str(self.copies)}

    def reveal(self, source: Path) -> Revealed:
        """Show ``source`` in the system's file manager, selected where it can be (Explorer)."""
        source = Path(source)
        if not source.is_file():
            raise FileNotFoundError(str(source))
        try:
            self._launcher(reveal_command(source))
        except OSError as error:
            # Not a FileNotFoundError: that says the image is gone (404), and here the file
            # manager is the one missing (no xdg-open).
            raise OSError(f"could not show {source.name}: {error}") from error
        return {"file": source.name, "folder": str(source.parent)}

    def _prune(self) -> None:
        """Keep the newest copies; one an editor still holds open is left for next time."""
        try:
            copies = sorted(
                (p for p in self.copies.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime
            )
        except OSError:
            return
        for old in copies[:-KEEP_COPIES]:
            try:
                old.unlink()
            except OSError:
                pass
