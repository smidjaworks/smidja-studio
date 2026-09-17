"""`POST /extract`: stage zero, decoding a video into frames from the page."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from ...services import extraction
from ...services.progress import ProgressBoard
from ..deps import get_progress_board, progress_id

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
def extract(
    body: ExtractBody,
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    # How many frames the video holds is not known up front -- a range
    # decodes past its end, and containers lie -- so the count of frames
    # kept is reported with no total.
    report = board.reporter(watch, "decoding video")
    try:
        output, manifest = extraction.extract_frames(
            body.video,
            body.output,
            force=body.force,
            start=body.start,
            end=body.end,
            max_frames=body.max_frames,
            on_progress=lambda _decoded, kept: report(kept, None),
        )
    finally:
        board.clear(watch)
    return {"output": str(output), "frames_extracted": manifest["frames_extracted"]}
