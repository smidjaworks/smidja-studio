"""Files handed in, checked before they are kept: declared kinds, sniffed content, limits, probes."""

from __future__ import annotations

from .errors import BadRegistry, Reason, Refused
from .kinds import (
    CLIPS,
    FLAC,
    GIF,
    JPEG,
    MP3,
    MP4,
    OGG,
    PICTURES,
    PNG,
    SOUNDS,
    WAV,
    WEBM,
    WEBP,
    Kind,
    Probe,
    limited,
    suffix_of,
)
from .registry import Checked, Registry, base64_length
from .sniff import sniff

__all__ = [
    "CLIPS",
    "FLAC",
    "GIF",
    "JPEG",
    "MP3",
    "MP4",
    "OGG",
    "PICTURES",
    "PNG",
    "SOUNDS",
    "WAV",
    "WEBM",
    "WEBP",
    "BadRegistry",
    "Checked",
    "Kind",
    "Probe",
    "Reason",
    "Refused",
    "Registry",
    "base64_length",
    "limited",
    "sniff",
    "suffix_of",
]
