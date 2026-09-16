"""`POST /extract`: stage zero, decoding a video into frames from the page."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, field_validator

from ...services import extraction

router = APIRouter()


class ExtractBody(BaseModel):
    video: str
    output: str | None = None
    force: bool = False
    start: float | None = None
    end: float | None = None
    max_frames: int | None = None

    @field_validator("video")
    @classmethod
    def _video_must_be_there(cls, value: str) -> str:
        if not value:
            raise ValueError("video is required")
        return value


@router.post("/extract")
def extract(body: ExtractBody) -> dict:
    output, manifest = extraction.extract_frames(
        body.video,
        body.output,
        force=body.force,
        start=body.start,
        end=body.end,
        max_frames=body.max_frames,
    )
    return {"output": str(output), "frames_extracted": manifest["frames_extracted"]}
