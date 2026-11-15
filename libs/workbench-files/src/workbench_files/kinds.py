"""A kind of file: what names it, what its bytes may be, how large it may be, who looks closer.

The ready-made kinds carry no limit and no probe; a host gives them its own with ``limited``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import PurePath

# A closer look at bytes that already passed as a kind: whether they really are one (a picture
# the host's reader opens, a sound its player reads). What it raises is the host's own failure.
Probe = Callable[[bytes], bool]


@dataclass(frozen=True)
class Kind:
    """One kind of file a registry takes.

    ``media`` is the host's word (``image``, ``audio``, ``video``, anything); the library never
    reads it beyond narrowing by it. ``suffixes`` are lower case with their dot, the first the
    one a file of this kind should carry. ``content`` is what a sniff may answer for it: MIME
    types or suffixes, as puremagic says them. ``max_bytes`` None is no limit. ``by_name``
    says the sniff is not to be trusted to know this kind (an mp3 without an ID3 tag): a file
    whose bytes say nothing and whose name says this kind is taken as one, and the probe decides.
    """

    id: str
    media: str
    suffixes: tuple[str, ...] = ()
    content: tuple[str, ...] = ()
    max_bytes: int | None = None
    probe: Probe | None = None
    by_name: bool = False

    def names(self, filename: str) -> bool:
        """Whether ``filename`` carries one of this kind's suffixes."""
        return suffix_of(filename) in self.suffixes

    def fits(self, size: int) -> bool:
        """Whether a file of ``size`` bytes is within this kind's limit."""
        return self.max_bytes is None or size <= self.max_bytes


def suffix_of(filename: str) -> str:
    """A file name's suffix, lower case with its dot ("" when it has none)."""
    return PurePath(filename).suffix.lower()


def limited(kinds: Iterable[Kind], max_bytes: int | None, probe: Probe | None = None) -> list[Kind]:
    """``kinds`` with the host's limit and, when given, its probe."""
    return [
        replace(kind, max_bytes=max_bytes, probe=probe if probe is not None else kind.probe)
        for kind in kinds
    ]


PNG = Kind("png", "image", (".png",), ("image/png",))
JPEG = Kind("jpeg", "image", (".jpg", ".jpeg"), ("image/jpeg",))
WEBP = Kind("webp", "image", (".webp",), ("image/webp",))
GIF = Kind("gif", "image", (".gif",), ("image/gif",))

# puremagic 1.x says audio/wave, 2.x audio/wav.
WAV = Kind("wav", "audio", (".wav",), ("audio/wav", "audio/wave", "audio/x-wav"))
# An Ogg file says only that it is Ogg: Vorbis, Opus or a video alike. The probe tells them apart.
OGG = Kind("ogg", "audio", (".ogg",), ("application/ogg", "audio/ogg"))
# An mp3 with no ID3 tag starts with a bare frame, which puremagic 1.x does not know.
MP3 = Kind("mp3", "audio", (".mp3",), ("audio/mpeg",), by_name=True)
FLAC = Kind("flac", "audio", (".flac",), ("audio/flac",))

MP4 = Kind("mp4", "video", (".mp4",), ("video/mp4",))
WEBM = Kind("webm", "video", (".webm",), ("video/webm",))

PICTURES = (PNG, JPEG, WEBP, GIF)
SOUNDS = (WAV, OGG, MP3, FLAC)
CLIPS = (MP4, WEBM)
