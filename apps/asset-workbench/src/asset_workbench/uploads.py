"""Files handed in from the person's disk: what each place takes, and how a file is checked.

The checking is workbench-files' (``libs/workbench-files``, docs/adr/0002): a file is the kind
its bytes say, within its kind's limit, and a kind's probe looks closer. This module is the
app's side of it: the kinds with the app's limits and probes (Pillow opens a picture, the
waveform's reader reads a sound), a registry per place, and ``read``, which hands a route the
checked file or raises the refusal the route says in its own code.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable

from PIL import Image

from prompt_forge.forges import MAX_CONTRACT_BYTES
from sprite_workbench.web.errors import Refusal
from workbench_files import PICTURES, SOUNDS, Checked, Kind, Refused, Registry, limited

from .services.references import MAX_SOUND_BYTES
from .thumbs import reads_as_sound
from .web.wire import MAX_UPLOAD_BYTES

MB = 1024 * 1024


def opens_as_picture(data: bytes) -> bool:
    """Whether Pillow knows the picture: the header only, enough to tell one from a text
    file renamed .png."""
    try:
        Image.open(io.BytesIO(data))
    except Exception:  # noqa: BLE001 -- whatever PIL raises, it is no picture the library can show
        return False
    return True


# A picture a browser draws and the library shows; a sound the library's tile can draw
# (``thumbs.peaks`` reads it with the same reader the probe asks).
PICTURE_KINDS = limited(PICTURES, MAX_UPLOAD_BYTES, probe=opens_as_picture)
SOUND_KINDS = limited(SOUNDS, MAX_SOUND_BYTES, probe=reads_as_sound)

# Import into the assets: pictures and sounds, narrowed by settings › assets › import.
MEDIA = Registry([*PICTURE_KINDS, *SOUND_KINDS])
# A sound added to the library (a character's sounds).
SOUND_FILES = Registry(SOUND_KINDS)
# A picture to render from (generate's sources): the pictures above, and whatever else Pillow
# opens (a bmp, a tiff), since ComfyUI loads it the same way.
SOURCE_PICTURES = Registry(
    PICTURE_KINDS,
    otherwise=Kind("picture", "image", max_bytes=MAX_UPLOAD_BYTES, probe=opens_as_picture),
)
# A file dropped where a picture is wanted and whoever takes it next says whether it is one (the
# board keeps it with Pillow, describe and a level's split send it to ComfyUI): the picture's
# limit, and nothing asked of its bytes here.
DROPPED_FILE = Registry((), otherwise=Kind("file", "image", max_bytes=MAX_UPLOAD_BYTES))


def parses_as_json(data: bytes) -> bool:
    """Whether the bytes are a JSON object: what a palette file is, before it is read as one."""
    try:
        return isinstance(json.loads(data.decode("utf-8-sig")), dict)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False


# A JSON file: text, so a sniff rarely knows it; its name vouches and the probe decides.
JSON = Kind(
    "json",
    "data",
    (".json",),
    ("application/json", ".json"),
    max_bytes=2 * MB,
    probe=parses_as_json,
    by_name=True,
)
# A palette imported into the saved palettes: extract-palette's JSON (tools/palette-extractor).
PALETTE_FILES = Registry([JSON])


# Godot's own text files: no sniff knows them, so the name vouches.
GODOT_TEXT = Kind(
    "godot",
    "data",
    (".tres", ".tscn"),
    ("text/plain", ".tres", ".tscn"),
    max_bytes=MAX_UPLOAD_BYTES,
    by_name=True,
)
# An exported file dropped to find what made it (game › Godot).
GAME_FILES = Registry([*PICTURE_KINDS, JSON, GODOT_TEXT])


# A forge imported for the writer (settings › LLM): a Markdown file, text a sniff does not know,
# so its name vouches. No probe: the route reads it with prompt-forge's reader next, whose
# ForgeError says why one is no forge. Its contract is held to 32 KB, the file to a little
# more for the front matter.
FORGE = Kind(
    "forge",
    "text",
    (".md",),
    ("text/markdown", ".md"),
    max_bytes=MAX_CONTRACT_BYTES + 8 * 1024,
    by_name=True,
)
FORGE_FILES = Registry([FORGE])

# A board zip carries its pictures, so it may be far larger than one dropped picture.
MAX_BOARD_ZIP_BYTES = 200 * MB


def opens_as_zip(data: bytes) -> bool:
    """Whether the bytes are a zip: what a board file is, before its board.json is looked for."""
    return zipfile.is_zipfile(io.BytesIO(data))


# A board brought back (board › import): its .smidjaboard or board zip, whatever its name says;
# a zip the probe opens, and the board reader then asks for its board.json.
BOARD_FILES = Registry(
    (), otherwise=Kind("board", "data", max_bytes=MAX_BOARD_ZIP_BYTES, probe=opens_as_zip)
)


def megabytes(refused: Refused) -> int:
    """The limit a too-large refusal was held to, in whole MB."""
    return (refused.limit or 0) // MB


def read(registry: Registry, name: str, data: str, said: Callable[[Refused], Refusal]) -> Checked:
    """The file ``name`` sent as base64 ``data``, checked as ``registry`` takes files; a file
    it does not take is refused as ``said`` puts it."""
    try:
        return registry.check_base64(name, data)
    except Refused as refused:
        raise said(refused) from None
