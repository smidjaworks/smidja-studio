"""Name and save the files ComfyUI produced: images, and video and audio too.

ComfyUI names its outputs (``ComfyUI_00012_.png``); we rename each to a stable
``prompt-<p>_<i>`` so a batch's files sort by prompt and are easy to trace back to
the manifest, keeping the extension the render came out as. ``media_of`` says what
a file is from that extension.
"""

from __future__ import annotations

from pathlib import Path


# What a saved file is, by its extension. An animated GIF or WebP stays an image: it is
# shown and kept like one, and a browser plays it in an <img>.
VIDEO_SUFFIXES = (".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v")
AUDIO_SUFFIXES = (".wav", ".flac", ".mp3", ".ogg", ".opus", ".m4a", ".aac")


def media_of(filename: str) -> str:
    """``image``, ``video`` or ``audio`` for a file name, by its extension."""
    suffix = Path(filename).suffix.lower()
    if suffix in VIDEO_SUFFIXES:
        return "video"
    if suffix in AUDIO_SUFFIXES:
        return "audio"
    return "image"


def output_name(prompt_index: int, image_index: int, source_filename: str) -> str:
    """A stable name for one saved file, keeping the render's extension."""
    suffix = Path(source_filename).suffix or ".png"
    return f"prompt-{prompt_index:03d}_{image_index}{suffix}"


def save_image(data: bytes, output_dir: str | Path, name: str) -> Path:
    """Write a file's bytes (an image, a clip, a track) under ``output_dir`` and return the path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / name
    path.write_bytes(data)
    return path
