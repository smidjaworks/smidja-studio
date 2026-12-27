"""Decode a video and yield its frames."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import av

from .earlier import take_out_earlier

# How far back to seek before `--start`, so the decoder has a keyframe to
# resume from and the first frames in range are fully reconstructed.
SEEK_BACKOFF_S = 2.0


@dataclass(frozen=True)
class ExtractedFrame:
    """A decoded frame that falls inside the requested range."""

    index: int  # the frame's number in the source video, counted from its first frame
    time_s: float  # presentation time in seconds
    frame: av.VideoFrame | None = None  # absent in unit tests

    @property
    def filename(self) -> str:
        return f"frame_{self.index:06d}_t{self.time_s:.3f}s.png"


def _frame_time(frame, stream, index: int) -> float:
    """Seconds from the video's first frame, falling back to the frame rate.

    A stream need not start at 0 (a transport stream, a clip cut with its timestamps kept), but
    a player shows its first frame as 0, and ``--start`` and ``--end`` are read off a player.
    """
    if frame.pts is not None and stream.time_base is not None:
        return float((frame.pts - (stream.start_time or 0)) * stream.time_base)
    rate = stream.average_rate or stream.guessed_rate
    return index / float(rate) if rate else 0.0


def _require_one_or_more(max_frames: int | None) -> None:
    if max_frames is not None and max_frames < 1:
        raise ValueError(f"max_frames must be 1 or more, not {max_frames}")


def _seek_before(container, stream, start: float) -> None:
    """Seek is keyframe-granular, so land early; the caller drops the excess."""
    target = max(0.0, start - SEEK_BACKOFF_S)
    offset = int(target / float(stream.time_base or Fraction(1, 1000)))
    container.seek(offset + (stream.start_time or 0), stream=stream)


def _first_index(frame, stream) -> int:
    """The source frame number of the first frame decoded after a seek.

    Seeking lands on a keyframe somewhere before ``start``, so counting from
    there would number frames from the seek point. The frame's own time says
    where it sits; the frames after it are counted on from that.
    """
    rate = stream.average_rate or stream.guessed_rate
    if frame.pts is None or stream.time_base is None or not rate:
        return 0
    first_pts = stream.start_time or 0
    return max(0, round(float((frame.pts - first_pts) * stream.time_base * rate)))


def iter_frames(
    path: str | Path,
    *,
    start: float | None = None,
    end: float | None = None,
    max_frames: int | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> Iterator[ExtractedFrame]:
    """Yield the frames of a video, in decode order.

    ``on_progress`` is called with (frames decoded, frames kept) as it goes.
    The two differ only where ``start``/``end`` exclude part of the video.
    ``max_frames``, when given, must be 1 or more.
    """
    _require_one_or_more(max_frames)
    kept = 0
    decoded = 0
    first = 0  # the source frame number of the first frame decoded

    with av.open(str(path)) as container:
        if not container.streams.video:
            raise ValueError(f"no video stream in {path}")
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"

        if start:
            _seek_before(container, stream, start)

        for frame in container.decode(stream):
            if start and decoded == 0:
                first = _first_index(frame, stream)
            index = first + decoded
            time_s = _frame_time(frame, stream, index)
            decoded += 1
            if on_progress is not None:
                on_progress(decoded, kept)

            if start is not None and time_s < start:
                continue
            if end is not None and time_s > end:
                break

            kept += 1
            yield ExtractedFrame(index=index, time_s=time_s, frame=frame)

            if max_frames is not None and kept >= max_frames:
                break

    if on_progress is not None:
        on_progress(decoded, kept)


def write_frames(
    path: str | Path,
    output_dir: str | Path,
    *,
    dry_run: bool = False,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    **kwargs,
) -> dict:
    """Extract frames to ``output_dir`` and return the manifest.

    With ``dry_run`` the frames are still decoded and counted, but nothing is
    written -- useful for sizing up a range before committing to disk. A range that
    holds no frame is a ``ValueError`` otherwise, and leaves no folder behind.

    With ``replace`` the frames an earlier run wrote there (as its manifest lists them)
    are removed once the new ones are written, and no other file; ``on_replaced`` is given how
    many went (in a dry run, would go).
    """
    path = Path(path)
    output_dir = Path(output_dir)

    # Wrap the caller's progress hook to learn the decode count, which is the
    # denominator the summary and manifest need.
    decoded = 0
    inner = kwargs.pop("on_progress", None)

    def track(seen: int, kept: int) -> None:
        nonlocal decoded
        decoded = seen
        if inner is not None:
            inner(seen, kept)

    records = []
    for extracted in iter_frames(path, on_progress=track, **kwargs):
        if not dry_run:
            if extracted.frame is None:
                raise ValueError(f"{extracted.filename} has no decoded frame to write")
            output_dir.mkdir(parents=True, exist_ok=True)
            extracted.frame.to_image().save(output_dir / extracted.filename)
        records.append(
            {
                "file": extracted.filename,
                "index": extracted.index,
                "time_s": round(extracted.time_s, 4),
            }
        )

    if not records and not dry_run:
        raise ValueError(f"no frame of {path} is in the range asked for; nothing written")

    manifest = _build_manifest(
        path, output_dir, records, decoded=decoded, dry_run=dry_run, **kwargs
    )
    if replace:
        kept = [path, *(output_dir / record["file"] for record in records)]
        gone = take_out_earlier(path, output_dir, kept, dry_run=dry_run)
        if on_replaced is not None:
            on_replaced(gone)
    if not dry_run:
        (output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8", newline="\n"
        )
    return manifest


def _build_manifest(
    path: Path, output_dir: Path, records: list[dict], *, decoded: int, dry_run: bool, **kwargs
) -> dict:
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        rate = stream.average_rate or stream.guessed_rate
        duration = float(container.duration / av.time_base) if container.duration else None
        source = {
            "path": _seen_from(path, output_dir),
            "duration_s": round(duration, 4) if duration else None,
            "fps": round(float(rate), 4) if rate else None,
            "width": stream.codec_context.width,
            "height": stream.codec_context.height,
            "total_frames": stream.frames or None,
        }

    return {
        "source": source,
        "settings": {
            "start": kwargs.get("start"),
            "end": kwargs.get("end"),
            "max_frames": kwargs.get("max_frames"),
            "dry_run": dry_run,
        },
        "frames_decoded": decoded,
        "frames_extracted": len(records),
        "frames": records,
    }


def _seen_from(path: Path, here: Path) -> str:
    """``path`` as a ``/``-separated path from ``here`` (the manifest's folder): relative, or
    absolute when no relative path reaches it (another drive). The same as sprite-packer's
    ``paths.folder_seen_from``, kept here since tools stand alone."""
    try:
        return Path(os.path.relpath(path.resolve(), here.resolve())).as_posix()
    except ValueError:
        return path.resolve().as_posix()
