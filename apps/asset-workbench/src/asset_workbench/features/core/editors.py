"""Other programs an image can be opened in: which are installed, and starting one on a copy.

A program is data, an ``EditorSpec``: a name, its file's names, and the directories it is usually
installed in. The ones the system has (Aseprite, GIMP and Krita everywhere; Clip Studio Paint,
Photoshop and Paint.NET on Windows) are joined by whatever the user lists in ``editors.yaml`` beside ``editors.json``,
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

A ``search_dirs`` entry is a path as a person types one (``~`` and the system's variables are read).
On Windows one ending in ``.exe`` is a whole file glob rather than a directory, for a program whose
executable is named differently in another place. A program with the id of a
built-in one replaces it. Where a program is looked for, in order: where the system recorded it
(Windows' App Paths), its ``search_dirs`` under every root (the system's program folders: Program
Files on Windows; ``/opt``, ``~/.local/bin`` and Flatpak's on Linux; and the yaml's own
``search_dirs``), Steam's libraries, then ``PATH``. What differs between systems is asked of
``platforms`` (ADR 0010). A path the user sets by hand in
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
import threading
import uuid
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypedDict

import yaml

from sprite_workbench.web.errors import Invalid
from workbench_core import JsonFile
from workbench_fs import FileSystem, for_name

from ... import platforms
from ...platforms import Command, Platform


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


def starter(platform: Platform) -> str:
    """The commented ``editors.yaml`` left to edit, its example a program of this system."""
    example = platform.programs.example
    names = ", ".join(spec.name for spec in builtin(platform))
    whole = "".join(f"; one ending in .{end} is a whole file" for end in platform.programs.endings)
    return f"""\
# Programs the "open in" menu can start, besides the ones built in
# ({names}).
# Edit this file, then press detect in settings > programs.
#
# search_dirs:               # looked in for every program
#   - {example.tools}
#
# programs:
#   - name: {example.name}    # the id is made from the name
#     exe: {example.file}
#     search_dirs:            # globs under each search root, or absolute{whole}
#       - {example.folder}
#     args: ["{{file}}"]        # optional; {{file}} is the copy
#     mark: {example.mark}                # optional two-letter badge
#     opens: [{", ".join(example.opens)}]   # optional; the file types it is offered for:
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
    # Its file's names, the likeliest first; a glob may be one.
    names: tuple[str, ...] = ()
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


# What each program the app knows opens. Which of them there are on this system, under what names
# and in which folders, is ``platforms``' word (``Programs.known``).
CATALOGUE: tuple[EditorSpec, ...] = (
    EditorSpec(
        "aseprite",
        "Aseprite",
        mark="As",
        # Its own documents and the formats it imports (psd since 1.3); no video.
        opens=_exts("ase aseprite png gif jpg jpeg webp bmp tga ico pcx pcc flc fli qoi psd"),
    ),
    EditorSpec(
        "clip-studio-paint",
        "Clip Studio Paint",
        mark="Cs",
        # File > open: its own documents, Photoshop's and the common pictures. A movie is only
        # imported into an animation from inside, never opened from the command line; no gif.
        opens=_exts("clip lip cmc png jpg jpeg bmp tif tiff tga psd psb webp"),
    ),
    EditorSpec(
        "photoshop",
        "Photoshop",
        mark="Ps",
        # Pictures, and a clip as a video layer on its timeline.
        opens=_exts(
            "psd psb png jpg jpeg jpe gif bmp dib tif tiff tga webp avif heic exr hdr"
            " pbm pgm ppm pcx mp4 m4v mov avi"
        ),
    ),
    EditorSpec(
        "gimp",
        "GIMP",
        mark="Gi",
        # GIMP 2.10 and 3; no video or sound.
        opens=_exts(
            "xcf png jpg jpeg jpe gif bmp tif tiff tga webp psd ico pcx pbm pgm ppm pnm"
            " xpm svg dds exr hdr heic heif avif jxl qoi ora"
        ),
    ),
    EditorSpec(
        "krita",
        "Krita",
        mark="Kr",
        # A video is imported as animation from inside, not opened from the command line.
        opens=_exts(
            "kra ora png jpg jpeg gif bmp tif tiff tga webp psd xcf exr heic heif avif jxl"
            " ico pbm pgm ppm svg qoi"
        ),
    ),
    EditorSpec(
        "paint-net",
        "Paint.NET",
        mark="Pn",
        # Without plugins: no psd.
        opens=_exts(
            "pdn png jpg jpeg jpe jfif gif bmp dib tif tiff tga webp heic avif dds ico jxl qoi"
        ),
    ),
)
_OPENS = {spec.id: spec.opens for spec in CATALOGUE}


def builtin(platform: Platform) -> list[EditorSpec]:
    """The programs known on ``platform``, as they are installed there."""
    known = platform.programs.known
    return [
        replace(
            spec,
            names=known[spec.id].names,
            search_dirs=known[spec.id].folders,
            steam=known[spec.id].steam,
            builtin=True,
        )
        for spec in CATALOGUE
        if spec.id in known
    ]


Finder = Callable[[], "dict[str, Path]"]
Launcher = Callable[[Command], None]
Revealer = Callable[[Path], None]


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
        (exe.strip(),),
        where,
        steam,
        args or ("{file}",),
        mark.strip() if isinstance(mark, str) else "",
        opens=opens,
    )
    return spec, None


def merge(user: list[EditorSpec], platform: Platform) -> list[EditorSpec]:
    """The built-in programs with the user's added, theirs replacing a built-in of the same id.
    One the app knows (on this system or another) that says nothing of what it opens keeps the
    app's list."""
    specs = {spec.id: spec for spec in builtin(platform)}
    for spec in user:
        specs[spec.id] = replace(spec, opens=spec.opens or _OPENS.get(spec.id, ()))
    return list(specs.values())


def _steam_commons(installs: list[Path]) -> list[Path]:
    """Every ``steamapps/common`` folder: each install's own and the libraries it lists."""
    libraries: list[Path] = []
    for steam in installs:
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


def _newest(pattern: str, platform: Platform) -> Path | None:
    """The program a glob finds with the highest name, so the newest version."""
    hits = sorted(Path(p) for p in glob.glob(pattern) if Path(p).is_file())
    return next((hit for hit in reversed(hits) if platform.programs.can_start(hit)), None)


def find(
    spec: EditorSpec,
    env: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    app_path: Callable[[str], Path | None] | None = None,
    extra_dirs: tuple[str, ...] | list[str] = (),
    platform: Platform | None = None,
) -> Path | None:
    """Where ``spec`` is installed, or ``None``.

    ``extra_dirs`` are the user's own search roots: the spec's directories are tried under
    them as under Program Files, and so are the folders directly in them. ``platform`` says
    where programs are installed (the one this runs on when not given), ``app_path`` where the
    system recorded one (the platform's own word when not given).
    """
    platform = platform or platforms.current()
    env = os.environ if env is None else env
    plain = [name for name in spec.names if not _wild(name)]
    for name in plain:
        recorded = (app_path or platform.programs.recorded)(name)
        if recorded is not None:
            return recorded
    for pattern in _patterns(spec, env, extra_dirs, platform):
        hit = _newest(pattern, platform)
        if hit:
            return hit
    return next((Path(found) for name in plain if (found := which(name))), None)


def _patterns(
    spec: EditorSpec,
    env: Mapping[str, str],
    extra_dirs: tuple[str, ...] | list[str],
    platform: Platform,
) -> Iterator[str]:
    """The globs ``find`` tries, in order: the spec's folders under each root, its absolute
    folders, the user's own roots and what is directly in them, then Steam's libraries."""
    files: FileSystem = for_name(platform.name)
    # Windows names are case-insensitive, but a dict is not: upper-case them once.
    upper = {name.upper(): value for name, value in env.items()}
    extra = [files.typed(folder, env) for folder in extra_dirs]
    folders: list[Path] = []
    for root in [*platform.programs.roots(upper), *extra]:
        folders += [root / entry for entry in spec.search_dirs]
    absolute = (files.typed(entry, env) for entry in spec.search_dirs)
    folders += [folder for folder in absolute if folder.is_absolute()]
    folders += [root / inside for root in extra for inside in ("", "*", "*/bin")]
    for common in _steam_commons(platform.programs.steam(upper)):
        folders += [common / folder for folder in spec.steam]
    for folder in folders:
        if folder.suffix[1:].lower() in platform.programs.endings:
            yield str(folder)  # an entry that names the program itself
        else:
            yield from (str(folder / name) for name in spec.names)


def find_all(specs: list[EditorSpec], extra_dirs: list[str], platform: Platform) -> dict[str, Path]:
    """Every given program that is installed, by id."""
    found = {}
    for spec in specs:
        path = find(spec, extra_dirs=extra_dirs, platform=platform)
        if path is not None:
            found[spec.id] = path
    return found


class EditorService:
    """The programs found at startup, the user's own choices about them, and opening an image."""

    def __init__(
        self,
        path: Path,
        *,
        finder: Finder | None = None,
        launcher: Launcher | None = None,
        revealer: Revealer | None = None,
        platform: Platform | None = None,
    ) -> None:
        self._platform = platform or platforms.current()
        self.path = Path(path)
        # The user's hand-edited list of programs and search directories, beside the state.
        self.config = self.path.with_name("editors.yaml")
        self.copies = self.path.with_name("opened")
        self._finder = finder
        # Starts a program and leaves it running on its own, whatever happens to the workbench.
        self._launcher = launcher or self._platform.processes.launch_detached
        self._revealer = revealer or self._platform.processes.reveal
        self._lock = threading.Lock()
        self._found: dict[str, Path] = {}
        self._specs: dict[str, EditorSpec] = {s.id: s for s in builtin(self._platform)}
        self._extra: list[str] = []
        self._problems: list[str] = []
        self._starter()
        self.scan()

    def _starter(self) -> None:
        """Leave a commented ``editors.yaml`` to edit, when there is none yet."""
        try:
            if not self.config.exists():
                self.config.parent.mkdir(parents=True, exist_ok=True)
                self.config.write_text(starter(self._platform), encoding="utf-8")
        except OSError:
            pass

    def _reload(self) -> None:
        """Read the yaml again; its programs join the built-in ones."""
        user, extra, problems = read_config(self.config)
        self._specs = {s.id: s for s in merge(user, self._platform)}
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
        return find_all(list(self._specs.values()), self._extra, self._platform)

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
                chosen = for_name(self._platform.name).typed(path)
                if not chosen.is_file():
                    raise Invalid("editor.not_a_file", "{path} is not a file", path=chosen)
                if not self._platform.programs.is_program(chosen):
                    raise Invalid(
                        "editor.not_a_program",
                        "{name} is not a program this system can start",
                        name=chosen.name,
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
        """Show ``source`` in the system's file manager, selected where it can be."""
        source = Path(source)
        if not source.is_file():
            raise FileNotFoundError(str(source))
        try:
            self._revealer(source)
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
