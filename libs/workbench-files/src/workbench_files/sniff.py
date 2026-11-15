"""What a file is by its bytes, as puremagic reads its magic numbers."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import puremagic

# puremagic leaves its argument untyped.
_magic_string = cast("Callable[[bytes], object]", puremagic.magic_string)


def sniff(data: bytes) -> list[str]:
    """What ``data`` may be: the MIME type and suffix of each of puremagic's best matches, as
    it says them (``image/png``, ``.png``). Only the matches it is surest of count: a longer
    signature beats the four bytes every RIFF file shares, which would call a WebP picture a
    WAV sound too. Empty when it knows nothing of the bytes."""
    if not data:
        return []
    try:
        matches = cast("list[object]", _magic_string(data))
    except puremagic.PureError:  # 1.x says it this way; 2.x answers an empty list
        return []
    surest = max((_confidence(match) for match in matches), default=0.0)
    said: list[str] = []
    for match in matches:
        if _confidence(match) < surest:
            continue
        for word in (getattr(match, "mime_type", ""), getattr(match, "extension", "")):
            if isinstance(word, str) and word and word not in said:
                said.append(word)
    return said


def _confidence(match: object) -> float:
    found = getattr(match, "confidence", 0.0)
    return float(found) if isinstance(found, (int, float)) else 0.0
