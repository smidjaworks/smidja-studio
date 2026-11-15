"""Files handed in from the person's disk: what each place takes, and how a file is checked.

The checking is workbench-files' (``libs/workbench-files``, docs/adr/0002): a file is the kind
its bytes say, within its kind's limit, and a kind's probe looks closer. This module is the
app's side of it: the kinds with the app's limits and probes (Pillow opens a picture, the
waveform's reader reads a sound), a registry per place, and ``read``, which hands a route the
checked file or raises the refusal the route says in its own code.
"""

from __future__ import annotations

import io
from collections.abc import Callable

from PIL import Image

from sprite_workbench.web.errors import Refusal
from workbench_files import PICTURES, SOUNDS, Checked, Refused, Registry, limited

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
