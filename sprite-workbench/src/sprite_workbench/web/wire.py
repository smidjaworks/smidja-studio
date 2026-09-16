"""Shared wire vocabulary: content types, cache headers, and the bodies
whose knobs the stages themselves validate."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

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
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".tga": "image/x-tga",
}

# Frames do not change under a running session, so the browser may as well
# keep them.
FRAME_CACHE = "max-age=3600"


class KnobBody(BaseModel):
    """A stage's knobs exactly as sent, declared nowhere: the stage is the
    one that knows them and the one whose complaints the page shows."""

    model_config = ConfigDict(extra="allow")

    def knobs(self) -> dict:
        return dict(self.__pydantic_extra__ or {})


class IdBody(BaseModel):
    id: str
