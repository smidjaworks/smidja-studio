"""Stage zero: a video decoded into a folder of frames for the stages to open."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ..refusals import Exists, Invalid

# Recognized as something `extract_frames` can decode, wherever a host browses
# a folder or checks an input -- not an attempt at an exhaustive list of
# every container ffmpeg/PyAV can open.
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def extract_frames(
    video_str: str,
    output_str: str | None,
    *,
    force: bool = False,
    start: float | None = None,
    end: float | None = None,
    max_frames: int | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[Path, dict]:
    """Decode `video_str` into an output folder, defaulting to one beside it.

    A destination that already holds files is refused unless `force` is set;
    a decode failure of any shape comes back as a `ValueError` so a host
    can answer it as a bad request rather than a crash. `on_progress` hears
    `(decoded, kept)` as the video goes by, as frame-extractor reports it.
    """
    # PyAV is loaded with the first video, not with every host that mounts the stages.
    from frame_extractor.extract import write_frames

    video = Path(video_str)
    if not video.is_file():
        raise Invalid("extract.no_video", "no such file: {path}", path=video_str)
    output = Path(output_str) if output_str else video.parent / "frames" / video.stem
    if not force and output.is_dir() and any(output.iterdir()):
        raise Exists(
            "extract.not_empty", "{path} is not empty; pass force to overwrite", path=output
        )
    try:
        manifest = write_frames(
            video,
            output,
            replace=force,
            start=start,
            end=end,
            max_frames=max_frames,
            on_progress=on_progress,
        )
    except Exception as exc:  # decode failures come from PyAV in many shapes
        raise ValueError(str(exc)) from exc
    return output, manifest
