"""Shared wire vocabulary: content types, cache headers, and base bodies."""

from __future__ import annotations

from pydantic import BaseModel

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    # The MIME type native ES modules require; anything else and the browser
    # refuses to run the file as JavaScript.
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}

# Images do not change under a running session, so the browser may keep them.
IMAGE_CACHE = "max-age=3600"


class IdBody(BaseModel):
    id: str
