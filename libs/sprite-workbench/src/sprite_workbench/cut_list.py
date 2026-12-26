"""A list of pictures cut into game pieces, each by the same chain of the tools, from one JSON file.

The file says once how the pictures are cut and, for a piece, what differs. One picture then goes
through, in this order, each step with the settings the list or the piece gives it:

- ``cut``: its background goes (background-remover), read off its edges unless a colour is named;
- ``inside``: what is left of it in gaps the piece closes in (sprite-cleaner);
- ``edge``: what is left of it along the cut (sprite-cleaner);
- ``shadows``: drawn shadows, each by its own colour (sprite-cleaner);
- ``trim`` and ``inset``: cut to the piece, then so many pixels off each side;
- ``size``: one exact size, or a width or a height the other side follows (frame-sizer).

A step set to ``false`` is left out, and ``"cut": false`` leaves only the trim and the size: a
whole picture brought to its size. Nothing here needs a game, a page or a frame set.

:func:`read_list` checks a file whole before anything is cut (:class:`ListError`);
:func:`cut_list` cuts its pieces, a few at a time, and goes on past one that fails.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from dataclasses import dataclass
from functools import partial
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import NotRequired, TypedDict, cast

from PIL import Image

from background_remover import (
    SAMPLE_FROM,
    parse_color,
    remove_background,
    sample_background,
)
from background_remover.mask import DEFAULT_HALO_TOLERANCE, DEFAULT_HALO_WIDTH
from frame_sizer.crop import CropSettings, crop_set
from frame_sizer.resize import MAX_SIZE, ResizeSettings, resize_set
from sprite_cleaner import CleanSettings, clean
from workbench_fs import current, name_problem, write_atomic_bytes

RGB = tuple[int, int, int]
# Shown what a step made: the step's name, and the picture after it.
OnStep = Callable[[str, Image.Image], None]

# How a picture is cut unless its list says otherwise: for a drawing on one flat, strong colour
# (green, magenta), which is what a picture model is asked for.
CUT_TOLERANCE = 60
INSIDE = (60, 4000)  # tolerance, and the largest patch that goes, in pixels
EDGE = (90, 400)
SHADOW = (40, 40000)
# Every part apart from the piece goes, however large: a piece is one thing unless it is told apart.
EVERY_LOOSE_PART = 1_000_000
CUT_METHODS = ("halo", "pixel", "smooth")
RESAMPLES = ("nearest", "smooth")
AT_ONCE = 4
# A cut that took less of the picture than this has most likely missed its background.
HARDLY_CUT = 0.001

SETTINGS = ("cut", "inside", "edge", "shadows", "speck_size", "trim", "inset", "size", "resample")


class ListError(ValueError):
    """The list cannot be used as it is written; nothing was cut."""


class PieceError(ValueError):
    """One piece cannot be made; the others go on."""


@dataclass(frozen=True)
class Cut:
    """How the background goes. ``color`` None: read off the picture's edges (``sample_from``)."""

    color: RGB | None = None
    method: str = CUT_METHODS[0]
    tolerance: int = CUT_TOLERANCE
    halo_width: int = DEFAULT_HALO_WIDTH
    halo_tolerance: int = DEFAULT_HALO_TOLERANCE
    everywhere: bool = True
    sample_from: str = SAMPLE_FROM[0]


@dataclass(frozen=True)
class Patches:
    """Patches of about one colour that go: how near it, and how large a patch may be."""

    tolerance: int
    leftover_size: int


@dataclass(frozen=True)
class Shadow:
    color: RGB
    patches: Patches


@dataclass(frozen=True)
class Size:
    """The size a piece gets: both sides, or one that the other follows."""

    width: int | None
    height: int | None

    def of(self, picture: tuple[int, int]) -> tuple[int, int]:
        wide, high = picture
        if self.width is None:
            assert self.height is not None
            return max(1, round(wide * self.height / high)), self.height
        return self.width, self.height or max(1, round(high * self.width / wide))


@dataclass(frozen=True)
class Piece:
    """One picture of the list, with every setting it is made by."""

    name: str
    picture: Path
    cut: Cut | None
    inside: Patches | None
    edge: Patches | None
    shadows: tuple[Shadow, ...] = ()
    speck_size: int = EVERY_LOOSE_PART
    trim: bool = False
    inset: tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, right, bottom
    size: Size | None = None
    resample: str = RESAMPLES[0]

    @property
    def file(self) -> str:
        return f"{self.name}.png"


@dataclass(frozen=True)
class CutList:
    """A list as read: its pieces, the folder they go into, and whether they may be written over."""

    source: Path
    output: Path
    pieces: tuple[Piece, ...]
    overwrite: bool = False

    def only(self, names: Collection[str]) -> tuple[Piece, ...]:
        """The pieces called ``names``, in the list's order; all of them when none is named."""
        if not names:
            return self.pieces
        there = {piece.name for piece in self.pieces}
        unknown = [name for name in names if name not in there]
        if unknown:
            raise ListError(f"the list has no piece called {', '.join(unknown)}")
        return tuple(piece for piece in self.pieces if piece.name in names)


class PieceDone(TypedDict):
    """What became of one piece: its size and how it was cut, or why it was not (``error``)."""

    name: str
    file: NotRequired[str]
    size: NotRequired[list[int]]
    color: NotRequired[str | None]  # the background taken out; None when nothing was cut
    shadows: NotRequired[int]
    trimmed: NotRequired[bool]
    note: NotRequired[str]
    error: NotRequired[str]


class ListDone(TypedDict):
    """What became of a list. ``left`` are the pieces not begun when its time was up."""

    output: str
    pieces: list[PieceDone]
    written: int
    refused: list[str]
    left: list[str]


# ---- reading the list ----------------------------------------------------------------------


def read_list(path: str | Path, *, output: str | Path | None = None) -> CutList:
    """The list in the JSON file ``path``, checked. Its folders are read from where it lies;
    ``output`` goes instead of the one it names."""
    source = Path(path)
    try:
        told = json.loads(source.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ListError(f"no such list: {source}") from None
    except UnicodeDecodeError:
        raise ListError(f"{source} is not a text file in UTF-8") from None
    except json.JSONDecodeError as wrong:
        raise ListError(
            f"{source} is not JSON: line {wrong.lineno}, column {wrong.colno}: {wrong.msg}"
        ) from None
    listed = _object(told, "the list")
    known = ("pictures", "output", "overwrite", "note", "pieces", *SETTINGS)
    _known(listed, known, "the list")
    folder = source.resolve().parent
    pictures = folder / _text(listed.get("pictures", "."), "pictures")
    if output is None and "output" not in listed:
        raise ListError('the list names no "output", the folder its pieces go into')
    into = Path(output) if output else folder / _text(listed["output"], "output")
    pieces = listed.get("pieces")
    if not isinstance(pieces, list) or not pieces:
        raise ListError('"pieces" must be a list of at least one piece')
    shared = {name: listed[name] for name in SETTINGS if name in listed}
    made = tuple(_piece(told, at, shared, pictures) for at, told in enumerate(pieces, 1))
    _told_apart(made, into)
    return CutList(source, into, made, _flag(listed.get("overwrite", False), "overwrite"))


def _piece(told: object, at: int, shared: Mapping[str, object], pictures: Path) -> Piece:
    where = f"piece {at}"
    given = _object(told, where)
    if "name" not in given:
        raise ListError(f'{where} has no "name"')
    name = _piece_name(given["name"], where)
    where = f"piece {name!r}"
    _known(given, ("name", "picture", "note", *SETTINGS), where)
    if given.get("cut") is False and given.get("shadows"):
        raise ListError(f"{where} is not cut, so no shadow can be taken out of it")
    picture = pictures / _text(given.get("picture", f"{name}.png"), f"{where}: picture")

    def setting(key: str, otherwise: object) -> object:
        return given.get(key, shared.get(key, otherwise))

    def step(key: str) -> dict[str, object] | None:
        """A step's own knobs, the piece's laid over the list's; None when it is left out."""
        knobs: dict[str, object] = {}
        asked = True
        for told in (shared.get(key, True), given.get(key, True)):
            if isinstance(told, bool):
                asked = asked and told
            else:
                asked, knobs = True, knobs | _object(told, f"{where}: {key}")
        return knobs if asked else None

    cut = _cut(step("cut"), where)
    size = setting("size", None)
    return Piece(
        name=name,
        picture=picture,
        cut=cut,
        inside=_patches(step("inside"), INSIDE, f"{where}: inside") if cut else None,
        edge=_patches(step("edge"), EDGE, f"{where}: edge") if cut else None,
        shadows=_shadows(setting("shadows", []), where) if cut else (),
        speck_size=_whole(setting("speck_size", EVERY_LOOSE_PART), f"{where}: speck_size"),
        trim=_flag(setting("trim", False), f"{where}: trim"),
        inset=_inset(setting("inset", 0), where),
        size=None if size is None else _size(size, where),
        resample=_one_of(setting("resample", RESAMPLES[0]), RESAMPLES, f"{where}: resample"),
    )


def _cut(told: dict[str, object] | None, where: str) -> Cut | None:
    if told is None:
        return None
    where = f"{where}: cut"
    _known(told, tuple(Cut.__dataclass_fields__), where)
    knobs: dict[str, object] = {}
    for name, value in told.items():
        said = f"{where}: {name}"
        if name == "color":
            knobs[name] = None if value is None else _color(value, said)
        elif name == "method":
            knobs[name] = _one_of(value, CUT_METHODS, said)
        elif name == "sample_from":
            knobs[name] = _one_of(value, SAMPLE_FROM, said)
        elif name == "everywhere":
            knobs[name] = _flag(value, said)
        else:
            knobs[name] = _whole(value, said, most=255)
    return Cut(**knobs)  # pyright: ignore[reportArgumentType]


def _patches(
    told: dict[str, object] | None, otherwise: tuple[int, int], where: str
) -> Patches | None:
    if told is None:
        return None
    _known(told, ("tolerance", "leftover_size"), where)
    return Patches(
        _whole(told.get("tolerance", otherwise[0]), f"{where}: tolerance", most=255),
        _whole(told.get("leftover_size", otherwise[1]), f"{where}: leftover_size"),
    )


def _shadows(told: object, where: str) -> tuple[Shadow, ...]:
    where = f"{where}: shadows"
    if not isinstance(told, list):
        raise ListError(f"{where} must be a list of colours")
    shadows = []
    for one in told:
        knobs = dict(_object({"color": one} if isinstance(one, str) else one, where))
        if "color" not in knobs:
            raise ListError(f'{where}: a shadow has no "color"')
        color = _color(knobs.pop("color"), where)
        patches = _patches(knobs, SHADOW, where)
        assert patches is not None
        shadows.append(Shadow(color, patches))
    return tuple(shadows)


def _size(told: object, where: str) -> Size:
    """``512`` is a width, ``x300`` a height, ``230x26`` both."""
    where = f"{where}: size"
    wide, _, high = str(told).lower().partition("x") if isinstance(told, str) else (told, "", "")
    sides = []
    for side in (wide, high):
        if isinstance(side, str):
            side = int(side) if side.isdecimal() else (None if side == "" else side)
        if side is not None and (isinstance(side, bool) or not isinstance(side, int)):
            raise ListError(f'{where} must be a width (512), "230x26" or "x300", not {told!r}')
        if side is not None and not 1 <= side <= MAX_SIZE:
            raise ListError(f"{where} must be 1 to {MAX_SIZE} pixels, not {side}")
        sides.append(side)
    if sides == [None, None]:
        raise ListError(f'{where} must be a width (512), "230x26" or "x300", not {told!r}')
    return Size(sides[0], sides[1])


def _inset(told: object, where: str) -> tuple[int, int, int, int]:
    where = f"{where}: inset"
    if isinstance(told, list):
        if len(told) != 4:
            raise ListError(f"{where} must be pixels, or [left, top, right, bottom]")
        left, top, right, bottom = (_whole(side, where) for side in told)
        return left, top, right, bottom
    side = _whole(told, where)
    return side, side, side, side


def _piece_name(told: object, where: str) -> str:
    """A piece's name, which is its file's: folders in it are made, and it stays in the output."""
    name = _text(told, f"{where}: name")
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if name.startswith(("/", "\\")) or ".." in parts or not parts:
        raise ListError(f"{where}: {name!r} is no name for a file in the output folder")
    for part in parts:
        if name_problem(part) is not None:
            raise ListError(f"{where}: {part!r} is a name not every system takes")
    return "/".join(parts)


def _told_apart(pieces: Sequence[Piece], output: Path) -> None:
    """Refuses two pieces of one file, and one that would be written over a picture of the list."""
    here = current()
    seen: dict[str, str] = {}
    for piece in pieces:
        file = piece.file.casefold()
        if file in seen:
            raise ListError(
                f"{seen[file]!r} and {piece.name!r} would both be written to {piece.file}"
            )
        seen[file] = piece.name
    pictures = {here.key(piece.picture) for piece in pieces}
    for piece in pieces:
        if here.key(output / piece.file) in pictures:
            raise ListError(f"{piece.name!r} would be written over a picture of the list")


def _object(told: object, where: str) -> dict[str, object]:
    if not isinstance(told, dict):
        raise ListError(f"{where} must be an object, {{ }}, not {told!r}")
    return cast("dict[str, object]", told)


def _known(told: Mapping[str, object], known: Iterable[str], where: str) -> None:
    known = tuple(known)
    unknown = [name for name in told if name not in known]
    if unknown:
        raise ListError(f"{where} has no {', '.join(unknown)}; it takes {', '.join(known)}")


def _text(told: object, where: str) -> str:
    if not isinstance(told, str) or not told.strip():
        raise ListError(f"{where} must be text, not {told!r}")
    return told


def _flag(told: object, where: str) -> bool:
    if not isinstance(told, bool):
        raise ListError(f"{where} must be true or false, not {told!r}")
    return told


def _whole(told: object, where: str, *, most: int | None = None) -> int:
    if isinstance(told, bool) or not isinstance(told, int) or told < 0:
        raise ListError(f"{where} must be a whole number of at least 0, not {told!r}")
    if most is not None and told > most:
        raise ListError(f"{where} must be 0 to {most}, not {told}")
    return told


def _one_of(told: object, allowed: Sequence[str], where: str) -> str:
    if told not in allowed:
        raise ListError(f"{where} must be one of {', '.join(allowed)}, not {told!r}")
    return str(told)


def _color(told: object, where: str) -> RGB:
    try:
        return parse_color(_text(told, where))
    except ValueError as wrong:
        raise ListError(f"{where}: {wrong}") from None


# ---- cutting -------------------------------------------------------------------------------


def cut_piece(
    image: Image.Image, piece: Piece, on_step: OnStep | None = None
) -> tuple[Image.Image, PieceDone]:
    """``image`` made into ``piece``, and what was done. ``on_step`` is shown what each step made."""
    done: PieceDone = {"name": piece.name, "file": piece.file, "color": None}
    made = on_step or (lambda _step, _picture: None)
    if piece.cut is not None:
        image = _cut_out(image, piece, piece.cut, done, made)
    if piece.trim:
        [image], _ = crop_set([image], CropSettings(None, room=0))
        made("trim", image)
    done["trimmed"] = piece.trim
    if any(piece.inset):
        image = _inset_by(image, piece.inset)
        made("inset", image)
    if piece.size is not None:
        width, height = piece.size.of(image.size)
        fitted = ResizeSettings(width, height, "stretch", "centre", piece.resample, trim=False)
        [image], _ = resize_set([image], fitted)
        made("size", image)
    done["size"] = list(image.size)
    return image, done


def _cut_out(
    image: Image.Image, piece: Piece, cut: Cut, done: PieceDone, made: OnStep
) -> Image.Image:
    """``image`` without its background, what is left of it and its shadows, said in ``done``."""
    color = _color_of(image, cut)
    image, cleared = _without_background(image, cut, color)
    done["color"] = "#{:02x}{:02x}{:02x}".format(*color)
    if cleared < HARDLY_CUT:
        done["note"] = "almost nothing was cut; the background may be another colour"
    made("cut", image)
    if piece.inside is not None:
        image = _without_patches(image, color, piece.inside, piece, enclosed=True)
        made("inside", image)
    if piece.edge is not None:
        image = _without_patches(image, color, piece.edge, piece)
        made("edge", image)
    for at, shadow in enumerate(piece.shadows, 1):
        image = _without_patches(image, shadow.color, shadow.patches, piece)
        made(f"shadow-{at}", image)
    done["shadows"] = len(piece.shadows)
    if image.getchannel("A").getbbox() is None:
        raise PieceError("nothing is left of it; the background may be another colour")
    return image


def _color_of(image: Image.Image, cut: Cut) -> RGB:
    if cut.color is not None:
        return cut.color
    try:
        return sample_background(image, sample_from=cut.sample_from)
    except ValueError:
        raise PieceError("its edge is see-through already, so there is no background") from None


def _without_background(image: Image.Image, cut: Cut, color: RGB) -> tuple[Image.Image, float]:
    done = remove_background(
        image,
        color,
        method=cut.method,
        tolerance=cut.tolerance,
        edges=not cut.everywhere,
        halo_width=cut.halo_width,
        halo_tolerance=cut.halo_tolerance,
    )
    return done.image, done.cleared


def _without_patches(
    image: Image.Image, color: RGB, patches: Patches, piece: Piece, enclosed: bool = False
) -> Image.Image:
    settings = CleanSettings(
        speck_size=piece.speck_size,
        background=color,
        tolerance=patches.tolerance,
        leftover_size=patches.leftover_size,
        enclosed=enclosed,
    )
    return clean(image, settings).image


def _inset_by(image: Image.Image, inset: tuple[int, int, int, int]) -> Image.Image:
    left, top, right, bottom = inset
    box = (left, top, image.width - right, image.height - bottom)
    if box[2] <= box[0] or box[3] <= box[1]:
        raise PieceError(f"its inset leaves nothing of its {image.width}x{image.height} pixels")
    return image.crop(box)


def _png(image: Image.Image) -> bytes:
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


def make_piece(
    piece: Piece, output: Path, *, steps: Path | None = None, dry_run: bool = False
) -> PieceDone:
    """``piece`` cut and written into ``output``; what stops it is its answer's ``error``.
    ``steps`` is the folder that keeps what each step made, a numbered picture per step."""
    kept: list[str] = []

    def keep(step: str, picture: Image.Image) -> None:
        kept.append(step)
        if steps is not None and not dry_run:
            file = steps / piece.name / f"{len(kept)}-{step}.png"
            file.parent.mkdir(parents=True, exist_ok=True)
            write_atomic_bytes(file, _png(picture))

    try:
        with Image.open(piece.picture) as opened:
            image = opened.convert("RGBA")
        image, done = cut_piece(image, piece, keep)
        if not dry_run:
            target = output / piece.file
            target.parent.mkdir(parents=True, exist_ok=True)
            write_atomic_bytes(target, _png(image))
        return done
    except FileNotFoundError:
        return {"name": piece.name, "error": f"{piece.picture} is not there"}
    except (OSError, ValueError) as why:  # a picture that cannot be read, or a step's refusal
        return {"name": piece.name, "error": str(why)}


def cut_list(
    listed: CutList,
    *,
    only: Collection[str] = (),
    steps: str | Path | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
    at_once: int = AT_ONCE,
    seconds: float | None = None,
    on_done: Callable[[PieceDone], None] | None = None,
) -> ListDone:
    """The pieces of ``listed`` (``only`` some) cut and written, ``at_once`` at a time.

    A piece that fails is answered with why, and the others go on. After ``seconds`` no further
    piece is begun: the ones begun are finished, the rest answered as ``left``.
    """
    pieces = listed.only(only)
    if not (dry_run or overwrite or listed.overwrite):
        _refuse_written_over(pieces, listed.output)
    make = partial(
        make_piece,
        output=listed.output,
        steps=None if steps is None else Path(steps),
        dry_run=dry_run,
    )
    made: dict[str, PieceDone] = {}
    for done in _made(
        pieces, make, at_once, None if seconds is None else time.monotonic() + seconds
    ):
        made[done["name"]] = done
        if on_done is not None:
            on_done(done)
    done = [made[piece.name] for piece in pieces if piece.name in made]
    refused = [one["name"] for one in done if "error" in one]
    return {
        "output": str(listed.output),
        "pieces": done,
        "written": 0 if dry_run else len(done) - len(refused),
        "refused": refused,
        "left": [piece.name for piece in pieces if piece.name not in made],
    }


def _refuse_written_over(pieces: Sequence[Piece], output: Path) -> None:
    there = [piece.file for piece in pieces if (output / piece.file).exists()]
    if there:
        raise ListError(
            f"{_few(there)} in {output} would be written over; pass --force, or say "
            '"overwrite": true in the list'
        )


def _made(
    pieces: Sequence[Piece], make: Callable[[Piece], PieceDone], at_once: int, until: float | None
) -> Iterator[PieceDone]:
    """Every piece as it is finished, in processes of their own when ``at_once`` is more than
    one; none is begun once the clock is at ``until``."""

    def is_time_left() -> bool:
        return until is None or time.monotonic() < until

    if at_once <= 1 or len(pieces) == 1:
        yield from (make(piece) for piece in pieces if is_time_left())
        return
    waiting = list(reversed(pieces))
    running: set[Future[PieceDone]] = set()
    with ProcessPoolExecutor(min(at_once, len(pieces))) as workers:
        while running or (waiting and is_time_left()):
            while waiting and len(running) < at_once and is_time_left():
                running.add(workers.submit(make, waiting.pop()))
            over, running = wait(running, return_when=FIRST_COMPLETED)
            yield from (one.result() for one in over)


def _few(names: Sequence[str]) -> str:
    """Names for a sentence: the first three, and how many more there are."""
    more = len(names) - 3
    return ", ".join(names[:3]) + (f" and {more} more" if more > 0 else "")
