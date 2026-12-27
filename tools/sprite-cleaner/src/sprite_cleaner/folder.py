"""One picture or a folder of them cleaned, and the results written."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image

from .clean import KINDS, Cleaned, CleanSettings, clean, is_cut
from .earlier import refuse_source, take_out_earlier
from .images import find_images

DEFAULT_DIR = Path("cleaned")
MANIFEST = "manifest.json"


@dataclass
class CleanedFile:
    """A picture read, what cleaning it did, and where it goes."""

    source: Path
    output: Path
    cleaned: Cleaned
    cut: bool  # False: nothing see-through in it, so its background is still there


def default_output(source: Path) -> Path:
    """``cleaned/<name>.png`` for a picture, ``cleaned/<folder>`` for a folder."""
    if source.is_file():
        return DEFAULT_DIR / f"{source.stem}.png"
    return DEFAULT_DIR / source.resolve().name


def plan(source: Path, output: Path, *, recursive: bool = False) -> list[tuple[Path, Path]]:
    """Which picture is written where.

    A folder's subfolders are kept. Two pictures of one name in one folder (``idle.png``,
    ``idle.jpg``) are refused: both would be written as ``idle.png``. So is an ``output`` that
    would touch what is read (a ValueError).
    """
    if source.is_file():
        into = output.is_dir() or not output.suffix
        target = output / f"{source.stem}.png" if into else output
        if target.is_file() and target.samefile(source):
            raise ValueError(
                f"the result would replace {target}, the picture it is made from; "
                "pick another output"
            )
        return [(source, target)]
    pairs = []
    seen: dict[str, Path] = {}
    for path in find_images(source, recursive=recursive):
        rel = path.relative_to(source).parent
        target = output / rel / f"{path.stem}.png"
        first = seen.setdefault(target.as_posix().lower(), path)
        if first != path:
            raise ValueError(
                f"{first.relative_to(source)} and {path.relative_to(source)} would both be "
                f"written to {target}; rename one of them"
            )
        pairs.append((path, target))
    if not pairs:
        raise ValueError(f"no images found in {source}")
    refuse_source(source, output, [path for path, _ in pairs], [target for _, target in pairs])
    return pairs


def clean_files(
    source: str | Path,
    output: str | Path | None = None,
    settings: CleanSettings | None = None,
    *,
    recursive: bool = False,
    dry_run: bool = False,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    on_done: Callable[[CleanedFile], None] | None = None,
) -> list[CleanedFile]:
    """Clean a picture or a folder of them. A folder gets a ``manifest.json`` beside its pictures.

    A dry run does the work and writes nothing.

    With ``replace`` the pictures an earlier run wrote into a folder's output (as its manifest lists
    them) are removed once the new ones are written, and no other file; ``on_replaced`` is given
    how many went (in a dry run, would go).
    """
    source = Path(source)
    output = default_output(source) if output is None else Path(output)
    settings = settings or CleanSettings()
    results = []
    for path, target in plan(source, output, recursive=recursive):
        with Image.open(path) as opened:
            image = opened.convert("RGBA")
        done = CleanedFile(path, target, clean(image, settings), is_cut(image))
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            done.cleaned.image.save(target)
        results.append(done)
        if on_done is not None:
            on_done(done)
    if source.is_dir() and replace:
        kept = [path for done in results for path in (done.source, done.output)]
        gone = take_out_earlier(source, output, kept, dry_run=dry_run)
        if on_replaced is not None:
            on_replaced(gone)
    if source.is_dir() and not dry_run:
        text = json.dumps(_manifest(source, output, settings, results), indent=2)
        (output / MANIFEST).write_text(text, encoding="utf-8", newline="\n")
    return results


def _manifest(
    source: Path, output: Path, settings: CleanSettings, results: list[CleanedFile]
) -> dict[str, object]:
    return {
        "source": {"dir": _seen_from(source, output), "count": len(results)},
        "settings": asdict(settings),
        "files": [_entry(source, output, done) for done in results],
    }


def _entry(source: Path, output: Path, done: CleanedFile) -> dict[str, object]:
    cleaned = done.cleaned
    return {
        "source": done.source.relative_to(source).as_posix(),
        "file": done.output.relative_to(output).as_posix(),
        "grid": cleaned.grid.cell if cleaned.grid else None,
        "counts": {kind: cleaned.count(kind) for kind in KINDS},
        "finds": [
            {"kind": find.kind, "box": list(find.box), "pixels": find.pixels}
            for find in cleaned.finds
        ],
    }


def _seen_from(folder: Path, output: Path) -> str:
    """The source folder as a path from the manifest's own folder (absolute across drives)."""
    try:
        return Path(os.path.relpath(folder.resolve(), output.resolve())).as_posix()
    except ValueError:
        return folder.resolve().as_posix()
